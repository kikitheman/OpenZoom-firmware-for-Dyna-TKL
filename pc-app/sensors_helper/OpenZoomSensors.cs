// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom sensor helper: reads CPU/GPU temperatures and fan speeds with LibreHardwareMonitorLib (MPL-2.0)
// and answers the OpenZoom PC app over UDP on the loopback interface only.
//
// Why a separate process: reading CPU sensors needs administrator rights (PawnIO driver). The helper runs
// elevated from a scheduled task, the app itself stays a normal user process.
//
// Protocol: the app sends any datagram to 127.0.0.1:47613; the helper answers that sender with one JSON
// object: {"v":1,"admin":true,"cpu":45.5,"gpu":50.0,"fan":1200,"gpufan":800,"fans":[["Fan #1",1200]],"err":""}
// Values are null when not known. Sensors are read at most once per second, and only when asked.
// The helper exits after IDLE_EXIT_MS without requests, so it costs nothing while the app is closed.
//
// Modes:  (none)        serve requests
//         --install     copy itself + libraries to Program Files and register the scheduled task (needs admin)
//         --uninstall   remove the task and the installed files (needs admin)
//         --once        print one JSON reading and exit (testing)
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using System.Threading;
using LibreHardwareMonitor.Hardware;

internal static class OpenZoomSensors
{
    private const int Port = 47613;
    private const int IdleExitMs = 90000;
    private const int MinReadMs = 1000;
    private const string TaskName = "OpenZoom Sensors";

    private static readonly string[] Libraries = {
        "LibreHardwareMonitorLib.dll", "HidSharp.dll", "DiskInfoToolkit.dll", "RAMSPDToolkit-NDD.dll",
        "BlackSharp.Core.dll", "System.Memory.dll", "System.Buffers.dll", "System.Numerics.Vectors.dll",
        "System.Runtime.CompilerServices.Unsafe.dll"
    };

    private static int Main(string[] args)
    {
        string mode = args.Length > 0 ? args[0] : "";
        try
        {
            if (mode == "--install") return Install();
            if (mode == "--uninstall") return Uninstall();
            if (mode == "--once")
            {
                Computer c = OpenComputer();
                Console.WriteLine(Read(c));
                c.Close();
                return 0;
            }
            return Serve();
        }
        catch (Exception e)
        {
            Console.Error.WriteLine(e.ToString());
            return 1;
        }
    }

    // ------------------------------------------------------------------ serving

    private static int Serve()
    {
        bool created;
        using (Mutex single = new Mutex(true, "Local\\OpenZoomSensorsHelper", out created))
        {
            if (!created) return 0; // already running
            try { Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.BelowNormal; } catch (Exception) { }

            UdpClient udp = new UdpClient(new IPEndPoint(IPAddress.Loopback, Port));
            udp.Client.ReceiveTimeout = 5000;
            Computer computer = OpenComputer();
            string last = null;
            int lastRead = 0;
            int lastRequest = Environment.TickCount;
            try
            {
                while (unchecked(Environment.TickCount - lastRequest) < IdleExitMs)
                {
                    IPEndPoint from = new IPEndPoint(IPAddress.Any, 0);
                    try
                    {
                        udp.Receive(ref from);
                    }
                    catch (SocketException)
                    {
                        continue; // timeout: check the idle limit
                    }
                    if (!IPAddress.IsLoopback(from.Address)) continue;
                    lastRequest = Environment.TickCount;
                    if (last == null || unchecked(Environment.TickCount - lastRead) >= MinReadMs)
                    {
                        last = Read(computer);
                        lastRead = Environment.TickCount;
                    }
                    byte[] reply = Encoding.UTF8.GetBytes(last);
                    try { udp.Send(reply, reply.Length, from); } catch (SocketException) { }
                }
            }
            finally
            {
                computer.Close();
                udp.Close();
            }
        }
        return 0;
    }

    private static Computer OpenComputer()
    {
        // Only what the keyboard screen shows: no storage, memory, network, controller or PSU scanning.
        Computer c = new Computer();
        c.IsCpuEnabled = true;
        c.IsGpuEnabled = true;
        c.IsMotherboardEnabled = true;
        c.Open();
        return c;
    }

    private static string Read(Computer computer)
    {
        double? cpu = null, cpuAny = null, gpu = null, gpuAny = null, gpuFan = null;
        List<KeyValuePair<string, double>> fans = new List<KeyValuePair<string, double>>();
        string err = "";
        foreach (IHardware hw in computer.Hardware)
        {
            try
            {
                hw.Update();
                foreach (IHardware sub in hw.SubHardware) sub.Update();
            }
            catch (Exception e)
            {
                err = hw.Name + ": " + e.Message;
                continue;
            }
            bool isGpu = hw.HardwareType == HardwareType.GpuNvidia || hw.HardwareType == HardwareType.GpuAmd ||
                         hw.HardwareType == HardwareType.GpuIntel;
            foreach (ISensor s in AllSensors(hw))
            {
                if (!s.Value.HasValue) continue;
                double v = s.Value.Value;
                if (double.IsNaN(v) || double.IsInfinity(v)) continue;
                string n = s.Name ?? "";
                if (hw.HardwareType == HardwareType.Cpu && s.SensorType == SensorType.Temperature && v > 0 && v < 150)
                {
                    // AMD: "Core (Tctl/Tdie)"; Intel: "CPU Package"
                    if (n == "Core (Tctl/Tdie)" || n == "CPU Package" || n == "Package" || n == "Core (Tctl)")
                        cpu = Max(cpu, v);
                    else
                        cpuAny = Max(cpuAny, v);
                }
                else if (isGpu && s.SensorType == SensorType.Temperature && v > 0 && v < 150)
                {
                    if (n == "GPU Core") gpu = Max(gpu, v);
                    else gpuAny = Max(gpuAny, v);
                }
                else if (isGpu && s.SensorType == SensorType.Fan && v > 0)
                {
                    gpuFan = Max(gpuFan, v);
                }
                else if (!isGpu && s.SensorType == SensorType.Fan && v > 0)
                {
                    fans.Add(new KeyValuePair<string, double>(n, v));
                }
            }
        }
        if (cpu == null) cpu = cpuAny;
        if (gpu == null) gpu = gpuAny;
        double? fan = null;
        foreach (KeyValuePair<string, double> f in fans)
        {
            if (f.Key.IndexOf("CPU", StringComparison.OrdinalIgnoreCase) >= 0) { fan = f.Value; break; }
        }
        if (fan == null) foreach (KeyValuePair<string, double> f in fans) fan = Max(fan, f.Value);

        StringBuilder sb = new StringBuilder(256);
        sb.Append("{\"v\":1,\"admin\":").Append(IsAdmin() ? "true" : "false");
        sb.Append(",\"cpu\":").Append(Num(cpu)).Append(",\"gpu\":").Append(Num(gpu));
        sb.Append(",\"fan\":").Append(Num(fan)).Append(",\"gpufan\":").Append(Num(gpuFan)).Append(",\"fans\":[");
        for (int i = 0; i < fans.Count; i++)
        {
            if (i > 0) sb.Append(',');
            sb.Append('[').Append(Str(fans[i].Key)).Append(',').Append(Num(fans[i].Value)).Append(']');
        }
        sb.Append("],\"err\":").Append(Str(err)).Append('}');
        return sb.ToString();
    }

    private static IEnumerable<ISensor> AllSensors(IHardware hw)
    {
        foreach (ISensor s in hw.Sensors) yield return s;
        foreach (IHardware sub in hw.SubHardware)
            foreach (ISensor s in sub.Sensors) yield return s;
    }

    private static double? Max(double? a, double b)
    {
        return a.HasValue && a.Value >= b ? a : b;
    }

    private static string Num(double? v)
    {
        return v.HasValue ? Math.Round(v.Value, 1).ToString(CultureInfo.InvariantCulture) : "null";
    }

    private static string Str(string s)
    {
        StringBuilder sb = new StringBuilder("\"");
        foreach (char ch in s ?? "")
        {
            if (ch == '"' || ch == '\\') sb.Append('\\').Append(ch);
            else if (ch < 0x20) sb.Append("\\u").Append(((int)ch).ToString("x4"));
            else sb.Append(ch);
        }
        return sb.Append('"').ToString();
    }

    private static bool IsAdmin()
    {
        using (WindowsIdentity id = WindowsIdentity.GetCurrent())
            return new WindowsPrincipal(id).IsInRole(WindowsBuiltInRole.Administrator);
    }

    // ------------------------------------------------------------------ install

    private static string InstallDir()
    {
        // Program Files: only administrators can replace the files the elevated task runs.
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "OpenZoom", "Sensors");
    }

    private static int Install()
    {
        if (!IsAdmin()) { Console.Error.WriteLine("--install needs administrator rights"); return 2; }
        string src = AppDomain.CurrentDomain.BaseDirectory;
        string dst = InstallDir();
        StopOthers(); // a running copy locks the files being replaced
        Directory.CreateDirectory(dst);
        string exe = Path.Combine(dst, "OpenZoomSensors.exe");
        File.Copy(Path.Combine(src, "OpenZoomSensors.exe"), exe, true);
        // The source folder is writable without administrator rights. A library is copied into the protected folder
        // first and then checked there (nothing can change it any more); one that is not the file this helper was
        // built with is removed, and nothing is registered to run.
        foreach (string lib in Libraries)
        {
            string copy = Path.Combine(dst, lib);
            File.Copy(Path.Combine(src, lib), copy, true);
            string want;
            if (!LibraryHashes.All.TryGetValue(lib, out want) || Sha256(copy) != want)
            {
                File.Delete(copy);
                Console.Error.WriteLine(lib + " is not the library this helper was built with");
                return 3;
            }
        }
        string notice = Path.Combine(src, "THIRD-PARTY-NOTICES.txt");
        if (File.Exists(notice)) File.Copy(notice, Path.Combine(dst, "THIRD-PARTY-NOTICES.txt"), true);

        // Runs as the signed-in user with highest privileges, only while that user is signed in.
        // The app starts it on demand (schtasks /run); the logon trigger starts it once at sign-in too.
        string user = WindowsIdentity.GetCurrent().Name;
        int rc = Run(Schtasks(), "/Create /F /TN \"" + TaskName + "\" /TR \"\\\"" + exe + "\\\"\" /SC ONLOGON /RU \"" + user +
                     "\" /IT /RL HIGHEST");
        return rc;
    }

    private static int Uninstall()
    {
        if (!IsAdmin()) { Console.Error.WriteLine("--uninstall needs administrator rights"); return 2; }
        Run(Schtasks(), "/Delete /F /TN \"" + TaskName + "\"");
        StopOthers();
        string dst = InstallDir();
        try { if (Directory.Exists(dst)) Directory.Delete(dst, true); } catch (Exception) { }
        return 0;
    }

    // Full path: by name alone Windows looks in this program's own folder first, so a planted schtasks.exe there would run as administrator.
    private static string Schtasks()
    {
        return Path.Combine(Environment.SystemDirectory, "schtasks.exe");
    }

    private static string Sha256(string path)
    {
        using (SHA256 h = SHA256.Create())
        using (FileStream f = File.OpenRead(path))
            return BitConverter.ToString(h.ComputeHash(f)).Replace("-", "").ToLowerInvariant();
    }

    private static void StopOthers()
    {
        foreach (Process p in Process.GetProcessesByName("OpenZoomSensors"))
        {
            if (p.Id != Process.GetCurrentProcess().Id) { try { p.Kill(); p.WaitForExit(3000); } catch (Exception) { } }
        }
    }

    private static int Run(string exe, string args)
    {
        ProcessStartInfo psi = new ProcessStartInfo(exe, args);
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        using (Process p = Process.Start(psi))
        {
            p.WaitForExit(15000);
            return p.HasExited ? p.ExitCode : -1;
        }
    }
}
