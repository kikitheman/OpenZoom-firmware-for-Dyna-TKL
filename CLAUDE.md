CLAUDE.md — Open Source Firmware for Meletrix Zoom Dyna
1. Project Overview
Project Name

OpenZoom Firmware

Objective

Develop a fully open-source, community-maintained firmware for the Meletrix Zoom Dyna keyboard, using QMK Firmware as the primary firmware foundation.

The goal is to replace the manufacturer's closed-source firmware with an open-source implementation that provides full keyboard functionality, wireless connectivity, display control, and hardware configuration.

The firmware should ultimately provide functionality comparable to, or better than, the original Meletrix firmware.

This is a hardware-specific firmware development project. Do not assume that existing QMK functionality will work without investigating the keyboard's actual hardware architecture.

Core Requirements

The firmware must support:

Wired USB connectivity.
Wireless 2.4 GHz connectivity, including the original wireless receiver if technically feasible.
Bluetooth connectivity.
Full control of the integrated LCD screen.
RGB lighting control.
Keyboard key mapping and configuration.
Battery monitoring and power management.
Connection mode switching.
Sleep and wake functionality.
Firmware updates through a documented and reliable flashing process.

The final result should be fully open source, with documented hardware dependencies and no dependency on proprietary Meletrix software.

2. Reference Materials

The following resources are the starting point for the project.

2.1 Experimental LCD Development

GitHub repository and experimental branch:

https://github.com/ozboar/zoom-sync/tree/feat/zoom-tkl-dyna

This branch contains early experimental development related to the Zoom TKL Dyna LCD.

Instructions:

Clone and inspect the repository.
Analyze the feat/zoom-tkl-dyna branch.
Identify all LCD-related code, hardware definitions, drivers, display protocols, and dependencies.
Understand how the display is initialized and controlled.
Identify what functionality is already implemented.
Identify incomplete, experimental, or potentially incorrect implementations.
Determine whether the implementation can be ported directly into the new firmware or requires adaptation.
Preserve useful existing work and credit the original author.
Do not assume that this implementation is complete or production-ready.

Use this branch as the primary starting point for LCD development.

2.2 Original Meletrix Firmware

The only original firmware currently available is a compiled proprietary firmware image:

(link to the vendor's download page omitted; the stock image is not part of this repository)

This is a compiled .hex firmware image, not source code.

Use it as a reference for hardware identification and compatibility research.

Tasks:

Download and preserve the original firmware.
Calculate and document its SHA-256 checksum.
Identify the firmware format and memory layout.
Investigate the microcontroller and architecture where possible.
Identify USB descriptors and other available hardware information.
Investigate peripheral initialization and hardware configuration where technically possible.
Determine whether the firmware contains identifiable LCD, RGB, wireless, Bluetooth, or battery-management components.
Document any useful findings.

The original firmware must remain untouched and must be preserved as a recovery reference.

Important restrictions:

Do not assume the proprietary firmware can be converted into QMK source code.
Do not copy proprietary implementation code into the open-source project.
Do not attempt to modify or redistribute the manufacturer's firmware.
Treat the firmware as a hardware-analysis reference only.
Clearly distinguish verified findings from educated guesses.

If reverse engineering is necessary, prioritize hardware identification, protocol documentation, and independently developed implementations.

3. Hardware Investigation — First Priority

Before implementing firmware functionality, establish the actual hardware architecture of the Zoom Dyna.

Do not start by blindly copying another keyboard's QMK configuration.

Investigate the following components:

Main Controller

Identify:

Main microcontroller manufacturer and model.
CPU architecture.
Flash and RAM capacity.
USB controller capabilities.
Available peripherals.
Clock configuration.
GPIO availability.
Existing bootloader.
Firmware flashing and recovery mechanism.

Determine whether the MCU is already supported by QMK or requires additional platform support.

Wireless Hardware

Identify all wireless-related components:

Bluetooth controller or integrated Bluetooth functionality.
2.4 GHz wireless controller.
Wireless receiver architecture.
Wireless communication interfaces.
Battery charging and monitoring circuitry.
Power management components.
Wireless antenna configuration.

Determine which wireless functions are implemented by the main MCU and which are handled by separate controllers.

Do not assume Bluetooth and 2.4 GHz wireless use the same hardware or communication protocol.

LCD Hardware

Identify:

LCD controller or driver IC.
Display resolution.
Display type.
Communication interface (SPI, I2C, parallel, or another interface).
GPIO connections.
Backlight control.
Display initialization sequence.
Available display memory and color capabilities.

Use the experimental LCD branch as the initial reference.

RGB Hardware

Identify:

RGB LED type.
LED driver IC, if present.
Communication protocol.
LED count.
Lighting zones.
Existing hardware limitations.
Hardware Documentation

Create a dedicated hardware documentation directory.

Document all verified findings, including component references, pin assignments, communication interfaces, and known uncertainties.

Never invent pin mappings or hardware specifications.

4. Firmware Architecture

Use QMK as the primary keyboard firmware framework.

The implementation should be modular, maintainable, and designed around the actual hardware architecture.

Suggested project structure:

openzoom/
├── CLAUDE.md
├── README.md
├── LICENSE
├── docs/
│   ├── hardware.md
│   ├── architecture.md
│   ├── lcd.md
│   ├── wireless.md
│   ├── flashing.md
│   └── development.md
├── firmware/
│   ├── qmk/
│   │   └── keyboards/
│   │       └── meletrix/
│   │           └── zoom_dyna/
│   └── drivers/
│       ├── lcd/
│       ├── wireless/
│       ├── bluetooth/
│       ├── battery/
│       └── rgb/
├── hardware/
│   ├── research/
│   └── reference/
├── tools/
└── tests/


Adapt this structure to the conventions of the QMK repository when necessary.

Do not create unnecessary abstractions. Prefer native QMK functionality wherever possible.

Keep hardware-specific implementations separated from generic keyboard functionality.

5. Connectivity Requirements

Connectivity is one of the most important parts of this project.

The firmware must aim to support all three original connection modes.

5.1 Wired USB

Implement:

USB HID keyboard functionality.
USB initialization and device configuration.
Key matrix scanning.
USB suspend and resume.
Wake-up functionality.
USB-based firmware updates where supported.
Stable operation across supported operating systems.

Wired USB should be the first fully functional connection mode.

5.2 Bluetooth

Investigate the actual Bluetooth hardware and determine the most appropriate implementation.

Required functionality:

Bluetooth Low Energy connectivity, if supported by the hardware.
Keyboard HID over GATT functionality.
Pairing and reconnection.
Multiple host profiles if hardware permits.
Connection status reporting.
Battery status reporting.
Connection switching.
Low-power operation.
Reliable wake-up and reconnection.

Investigate whether the existing hardware can support QMK with an external Bluetooth controller or requires a separate wireless firmware component.

Do not assume that QMK itself provides all required Bluetooth functionality.

5.3 Proprietary 2.4 GHz Wireless

Investigate how the original Meletrix 2.4 GHz wireless functionality works.

Determine:

Whether the keyboard has a dedicated wireless controller.
Whether the original receiver is programmable or requires a proprietary protocol.
Whether communication can be independently implemented.
Whether the wireless controller communicates with the main MCU through SPI, UART, USB, or another interface.
Whether the original receiver can be retained without proprietary firmware dependencies.

The goal is to preserve compatibility with the original receiver if technically achievable.

If this is not possible, document the limitations and investigate an open-source alternative.

Do not claim 2.4 GHz support until it has been demonstrated using real hardware.

5.4 Connection Management

Create a unified connection-management component.

It should provide:

Wired mode.
Bluetooth mode.
2.4 GHz mode.
Connection state detection.
Host switching.
Connection priority management.
Automatic reconnection where supported.
LCD connection status integration.

The system must prevent conflicting connection states and ensure reliable keyboard input during mode changes.

6. LCD Display Development

The LCD is a major feature of this project and should receive dedicated development attention.

Use the experimental LCD implementation as the starting point.

Create a standalone LCD driver that can be integrated with the QMK keyboard firmware.

Required Display Functionality

Implement the following functionality where supported by the display hardware:

Display initialization.
Display power management.
Brightness control.
Screen clearing and rendering.
Text rendering.
Bitmap and icon rendering.
Battery percentage.
Current connection mode.
Bluetooth connection status.
2.4 GHz connection status.
Active keyboard layer.
Caps Lock and other keyboard indicators.
RGB lighting status.
Custom user-defined screens.
Display Architecture

Separate the display driver from the screen rendering logic.

Suggested architecture:

LCD hardware driver.
Display initialization.
Graphics rendering.
Screen layout management.
Status information provider.
User-configurable display settings.

Avoid tightly coupling LCD functionality to QMK internals.

The display should be able to receive keyboard and system state information through a well-defined interface.

Future Possibilities

Once basic display functionality is stable, investigate:

Custom animations.
User-defined images.
Custom boot screens.
Animated battery indicators.
Connection transition animations.
Configurable display layouts.
Additional screen widgets.

Prioritize reliability and low resource consumption over visual complexity.

7. RGB Lighting

Implement native RGB functionality where the hardware allows it.

Investigate compatibility with QMK's RGB Matrix or RGB Light subsystems.

Required features:

RGB on/off.
Brightness adjustment.
Hue and saturation control.
Supported lighting effects.
Per-key or per-zone control, depending on hardware.
Persistent configuration where feasible.
Synchronization with the LCD status interface.

Do not assume the existing LED hardware is directly compatible with standard QMK RGB drivers.

8. Battery and Power Management

Investigate the battery monitoring and power-management hardware.

Implement:

Battery voltage monitoring.
Battery percentage estimation where possible.
Charging status.
Low-battery warnings.
LCD battery indicators.
Wireless sleep management.
Display sleep.
Keyboard sleep and wake.
Power-efficient wireless operation.

Ensure that power-management functionality does not interfere with keyboard input or wireless reconnection.

9. Development Methodology

Work incrementally.

Do not attempt to implement the entire firmware in one step.

Follow these development phases.

Phase 1 — Hardware Research
Inspect the experimental LCD repository.
Analyze the original firmware image.
Identify the MCU.
Identify the wireless hardware.
Identify the LCD controller.
Identify RGB and battery-management components.
Establish the hardware architecture.
Document verified findings and unknowns.

Deliverable: A complete hardware investigation report.

Do not proceed with assumptions about unidentified hardware.

Phase 2 — QMK Foundation
Set up the QMK development environment.
Create the Zoom Dyna keyboard definition.
Implement the correct MCU/platform configuration.
Configure the key matrix.
Configure USB HID.
Implement basic key mapping.
Verify compilation.

Deliverable: A minimal QMK firmware that compiles and supports wired keyboard functionality, with hardware testing where possible.

Phase 3 — LCD Integration
Port or adapt the experimental LCD implementation.
Implement the LCD hardware driver.
Implement initialization and rendering.
Display basic keyboard information.
Implement connection and battery indicators.
Test display reliability.

Deliverable: A working LCD implementation integrated into the keyboard firmware.

Phase 4 — RGB Integration
Identify and configure the RGB hardware.
Implement basic RGB control.
Integrate supported lighting effects.
Test power consumption and stability.

Deliverable: Working RGB functionality.

Phase 5 — Wireless Integration

Investigate and implement Bluetooth and 2.4 GHz connectivity independently.

Integrate the Bluetooth controller.
Implement Bluetooth HID functionality.
Investigate the original 2.4 GHz receiver.
Implement wireless connection management.
Implement host switching.
Integrate wireless status into the LCD.

Deliverable: Functional wireless connectivity, with each mode independently verified.

Phase 6 — Battery and Power Management
Implement battery monitoring.
Implement charging status.
Implement sleep and wake.
Optimize power consumption.
Test wireless battery life.

Deliverable: Stable power management.

Phase 7 — Integration and Release
Integrate all supported features.
Test simultaneous subsystem operation.
Fix stability issues.
Document limitations.
Create reproducible builds.
Create firmware flashing instructions.
Publish the open-source repository.

Deliverable: A documented and usable open-source firmware release.

10. Testing and Validation

Every feature must be tested independently before being integrated into the final firmware.

Maintain a testing checklist.

Wired
USB detection.
Keyboard input.
Key combinations.
Layer switching.
Sleep and wake.
Reconnection.
Bluetooth
Pairing.
Keyboard input.
Reconnection.
Host switching.
Sleep and wake.
Battery reporting.
2.4 GHz
Receiver detection.
Pairing or binding.
Keyboard input.
Reconnection.
Host switching.
Latency and stability.
LCD
Initialization.
Rendering.
Brightness.
Status updates.
Sleep and wake.
Long-term stability.
RGB
Initialization.
Lighting effects.
Brightness.
Configuration persistence.
Power consumption.
Integration

Verify that:

LCD updates do not interfere with keyboard scanning.
RGB operations do not cause input latency.
Wireless operations do not block keyboard processing.
Battery monitoring does not destabilize the firmware.
Connection switching does not result in lost or duplicated keystrokes.

Maintain a record of tested functionality and hardware configurations.

Never mark a feature as working based only on successful compilation.

11. Firmware Safety and Recovery

The original Meletrix firmware is currently the only known recovery reference.

Protect it throughout development.

Requirements:

Preserve the original HEX file.
Document its checksum.
Identify the original bootloader.
Determine the correct flashing procedure.
Investigate whether the bootloader can be retained.
Establish a reliable recovery procedure before testing experimental firmware.
Never overwrite bootloader regions without verified justification.
Never flash an image built for an unidentified MCU or hardware revision.

Prefer reversible development steps.

Clearly document any risk of permanently disabling the keyboard.

12. Open-Source Requirements

The project should be suitable for public release and community contributions.

Requirements:

Use an appropriate open-source license.
Respect QMK licensing requirements.
Preserve attribution for existing LCD development.
Document third-party dependencies.
Avoid proprietary binaries and closed-source runtime dependencies.
Provide reproducible build instructions.
Document hardware compatibility.
Provide contribution guidelines.
Maintain a public issue tracker.

All independently developed firmware code should be available in the repository.

Clearly identify any unavoidable proprietary hardware dependencies.

13. Claude Development Rules

These rules must be followed throughout the project.

Research Before Implementation

Never guess hardware specifications, pin assignments, communication protocols, MCU models, or display controllers.

If information is unavailable, investigate it and document the uncertainty.

Incremental Development

Implement one subsystem at a time.

Do not introduce multiple untested changes simultaneously.

Preserve Existing Work

Inspect the experimental LCD branch carefully before writing a replacement.

Reuse useful code where licensing permits.

Do not discard working implementations without a technical reason.

Verify Every Change

After each meaningful implementation:

Review the modified files.
Check compatibility with the target QMK version.
Compile the firmware.
Run relevant tests.
Document what was verified.
Identify remaining limitations.
No Fake Functionality

Never implement placeholder functionality that appears operational but does not actually communicate with the hardware.

If a feature cannot yet be implemented, document it as incomplete.

Distinguish between:

Implemented.
Compiles successfully.
Tested in simulation.
Tested on physical hardware.
Fully verified.
Maintain Documentation

Keep hardware.md, architecture.md, lcd.md, wireless.md, and flashing.md updated as the project develops.

Record important technical decisions and explain why they were made.

Ask Before Risky Operations

Before any operation that could brick the keyboard, overwrite firmware, erase bootloader data, or permanently alter hardware configuration, explain the risks and obtain confirmation.

14. Definition of Done

The project will be considered mature when it provides:

A reproducible open-source QMK-based firmware build.
Fully functional wired USB keyboard operation.
Working Bluetooth connectivity.
Working 2.4 GHz connectivity, preferably with the original receiver.
Functional LCD control and rendering.
RGB lighting control.
Battery monitoring.
Power management.
Connection switching.
Reliable firmware flashing and recovery.
Complete documentation.
A public open-source repository.

A feature must not be considered complete until it has been tested on the actual Zoom Dyna hardware.

15. First Task — Start Here

Do not immediately start writing firmware.

Your first assignment is to conduct a technical investigation of the Meletrix Zoom Dyna.

Start with these tasks:

Clone and inspect the experimental LCD branch.
Inspect the repository structure and identify the LCD implementation.
Download and analyze the original Meletrix HEX firmware.
Research the Zoom Dyna hardware architecture.
Identify the main MCU and all secondary controllers.
Investigate how wired, Bluetooth, and 2.4 GHz connectivity are implemented.
Identify the LCD controller and communication interface.
Determine the compatibility of the hardware with QMK.
Identify any components that will require custom drivers or separate firmware.
Produce a technical feasibility report.

The report must include:

Confirmed hardware components.
Unconfirmed hardware components.
Existing open-source code that can be reused.
QMK compatibility assessment.
LCD implementation assessment.
Bluetooth feasibility.
2.4 GHz feasibility.
Recommended firmware architecture.
Known technical risks.
Recommended development sequence.

For every conclusion, distinguish between verified information and assumptions.

At the end of the investigation, present a proposed implementation roadmap and wait for approval before beginning major firmware implementation.

The ultimate objective is a genuinely open-source, fully functional firmware replacement for the Meletrix Zoom Dyna, not simply a QMK port that supports basic wired typing.

