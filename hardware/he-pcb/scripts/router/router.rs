// Two-layer grid router with rip-up and retry (negotiated congestion). Reads a job from stdin, writes tracks and vias.
// Tracks run on the top and bottom layers; the inner layers are power planes that are reached with a via.
use std::cmp::Ordering;
use std::collections::BinaryHeap;
use std::io::Read;

const FREE: u16 = 0;
const WALL: u16 = u16::MAX;

#[derive(PartialEq)]
struct Item(f32, u32);
impl Eq for Item {}
impl Ord for Item {
    fn cmp(&self, o: &Self) -> Ordering {
        o.0.partial_cmp(&self.0).unwrap().then(self.1.cmp(&o.1))
    }
}
impl PartialOrd for Item {
    fn partial_cmp(&self, o: &Self) -> Option<Ordering> {
        Some(self.cmp(o))
    }
}

struct Job {
    net: u16,
    wide: usize,
    pins: Vec<(usize, usize, usize)>, // layer, x, y
    plane: bool,                      // first pin ends at any allowed via inside the net's plane area; more pins are wired to it
}

struct Zone {
    net: u16,
    r: [f64; 4],
}

type Path = Vec<Vec<u32>>; // list of cell chains; a layer change inside a chain is a via

fn main() {
    let mut text = String::new();
    std::io::stdin().read_to_string(&mut text).unwrap();
    let mut lines = text.lines();
    let head: Vec<f64> = lines.next().unwrap().split_whitespace().map(|v| v.parse().unwrap()).collect();
    let (x0, y0, w, h, cell) = (head[0], head[1], head[2] as usize, head[3] as usize, head[4]);
    let half = [head[5] / 2.0, head[6] / 2.0, head[7] / 2.0]; // thin track, wide track, via
    let clr = head[8];
    let n = w * h;
    let mut own = vec![vec![FREE; n * 2]; 3];
    let mut jobs: Vec<Job> = vec![];
    let mut zones: Vec<Zone> = vec![];
    for l in lines {
        let t: Vec<&str> = l.split_whitespace().collect();
        if t.is_empty() {
            continue;
        }
        let f = |i: usize| t[i].parse::<f64>().unwrap();
        match t[0] {
            // S layers net cx cy half_w half_h angle clearance is_pad
            "S" => {
                let (mask, net) = (f(1) as usize, if t[2] == "-1" { WALL } else { f(2) as u16 });
                let (cx, cy, hw, hh, c, pad) = (f(3), f(4), f(5), f(6), f(8), t[9] == "1");
                let (s, co) = f(7).to_radians().sin_cos();
                for k in 0..3 {
                    let r = half[k] + c.max(if net == WALL { 0.0 } else { clr });
                    let ext = (hw * hw + hh * hh).sqrt() + r + cell;
                    let (ax, bx) = (((cx - ext - x0) / cell).max(0.0) as usize, (((cx + ext - x0) / cell) as usize + 1).min(w - 1));
                    let (ay, by) = (((cy - ext - y0) / cell).max(0.0) as usize, (((cy + ext - y0) / cell) as usize + 1).min(h - 1));
                    for y in ay..=by {
                        for x in ax..=bx {
                            let (dx, dy) = (x0 + x as f64 * cell - cx, y0 + y as f64 * cell - cy);
                            let (u, v) = ((dx * co - dy * s).abs() - hw, (dx * s + dy * co).abs() - hh);
                            let d = (u.max(0.0).powi(2) + v.max(0.0).powi(2)).sqrt();
                            for lay in 0..2 {
                                if k < 2 && mask >> lay & 1 == 0 {
                                    continue;
                                }
                                let o = &mut own[k][lay * n + y * w + x];
                                if d < r - 1e-6 {
                                    let me = if k == 2 && pad && d < half[2] + 0.05 { WALL } else { net };
                                    *o = if *o == FREE || *o == me { me } else { WALL };
                                }
                            }
                        }
                    }
                }
            }
            "Z" => zones.push(Zone { net: f(1) as u16, r: [f(2), f(3), f(4), f(5)] }),
            // N net wide plane then layer x y ...
            "N" => {
                let mut pins = vec![];
                let mut i = 4;
                while i < t.len() {
                    pins.push((f(i) as usize, ((f(i + 1) - x0) / cell).round() as usize, ((f(i + 2) - y0) / cell).round() as usize));
                    i += 3;
                }
                jobs.push(Job { net: f(1) as u16, wide: f(2) as usize, plane: f(3) == 1.0, pins });
            }
            _ => panic!("line {}", l),
        }
    }
    let disc = |r: f64| -> Vec<(i32, i32)> {
        let m = (r / cell).ceil() as i32;
        let mut v = vec![];
        for y in -m..=m {
            for x in -m..=m {
                if ((x * x + y * y) as f64).sqrt() * cell < r - 1e-6 {
                    v.push((x, y));
                }
            }
        }
        v
    };
    // discs[a][b]: cells where an element of class b would touch an element of class a
    let discs: Vec<Vec<Vec<(i32, i32)>>> = (0..3).map(|a| (0..3).map(|b| disc(half[a] + clr + half[b] + if a == 2 && b == 2 { 0.1 } else { 0.0 })).collect()).collect();
    let mut occ = vec![vec![0i16; n * 2]; 3];
    let mut hist = vec![0f32; n * 2];
    let mut routes: Vec<Path> = jobs.iter().map(|_| vec![]).collect();
    let mut order: Vec<usize> = (0..jobs.len()).collect();
    let span = |j: &Job| -> usize { j.pins.iter().map(|p| p.1 + p.2).max().unwrap() - j.pins.iter().map(|p| p.1 + p.2).min().unwrap() };
    order.sort_by_key(|&i| (!jobs[i].plane, span(&jobs[i])));
    let mut dist = vec![f32::MAX; n * 2];
    let mut from = vec![u32::MAX; n * 2];
    let mut pres = 0.6f32;
    let start = std::time::Instant::now();
    let limit: f64 = std::env::args().nth(1).map_or(30.0, |v| v.parse().unwrap()); // seconds
    let mut redo = vec![true; jobs.len()];
    let mut round = 0;
    loop {
        let mut bad = 0;
        let mut failed = vec![];
        for &ji in &order {
            if !redo[ji] {
                continue;
            }
            let job = &jobs[ji];
            stamp(&routes[ji], job.wide, -1, &mut occ, &discs, w, h, n);
            let mut tree: Vec<u32> = vec![(job.pins[0].0 * n + job.pins[0].2 * w + job.pins[0].1) as u32];
            let mut left: Vec<u32> = job.pins[1..].iter().map(|p| (p.0 * n + p.2 * w + p.1) as u32).collect();
            let mut path: Path = vec![];
            loop {
                if left.is_empty() && !(job.plane && path.is_empty()) {
                    break;
                }
                let down = job.plane && path.is_empty(); // first the via to the plane, then any other pins by wire
                let mut touched: Vec<u32> = vec![];
                let mut heap = BinaryHeap::new();
                let goals: Vec<(i32, i32)> = left.iter().map(|&c| ((c as usize % n % w) as i32, (c as usize % n / w) as i32)).collect();
                let ahead = |c: usize| -> f32 {
                    if down {
                        return 0.0;
                    }
                    let (x, y) = ((c % n % w) as i32, (c % n / w) as i32);
                    goals.iter().map(|g| { let (a, b) = ((g.0 - x).abs(), (g.1 - y).abs()); a.max(b) as f32 + 0.41 * a.min(b) as f32 }).fold(f32::MAX, f32::min)
                };
                for &c in &tree {
                    dist[c as usize] = 0.0;
                    from[c as usize] = c;
                    touched.push(c);
                    heap.push(Item(ahead(c as usize), c));
                }
                let mut goal = None;
                while let Some(Item(f, c)) = heap.pop() {
                    let cu = c as usize;
                    let d = dist[cu];
                    if f > d + ahead(cu) + 0.01 + d * 1e-5 {
                        continue;
                    }
                    let (lay, y, x) = (cu / n, cu % n / w, cu % n % w);
                    if !down && left.contains(&c) {
                        goal = Some(c);
                        break;
                    }
                    if down && lay == 1 - job.pins[0].0 {
                        goal = Some(c); // arrived on the other side: that means a via was placed
                        break;
                    }
                    for (dx, dy, len) in [(1i32, 0i32, 1.0f32), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.42), (1, -1, 1.42), (-1, 1, 1.42), (-1, -1, 1.42)] {
                        let (nx, ny) = (x as i32 + dx, y as i32 + dy);
                        if nx < 0 || ny < 0 || nx >= w as i32 || ny >= h as i32 {
                            continue;
                        }
                        let q = lay * n + ny as usize * w + nx as usize;
                        let o = own[job.wide][q];
                        if o != FREE && o != job.net {
                            continue;
                        }
                        let nd = d + len * (1.0 + hist[q]) * (1.0 + pres * occ[job.wide][q] as f32);
                        if nd < dist[q] {
                            dist[q] = nd;
                            from[q] = c;
                            touched.push(q as u32);
                            heap.push(Item(nd + ahead(q), q as u32));
                        }
                    }
                    let q = (1 - lay) * n + y * w + x;
                    let (o, o2) = (own[2][y * w + x], own[2][n + y * w + x]);
                    let via_ok = (o == FREE || o == job.net) && (o2 == FREE || o2 == job.net);
                    let (px, py) = (x0 + x as f64 * cell, y0 + y as f64 * cell);
                    let in_zone = !down || zones.iter().any(|z| z.net == job.net && px > z.r[0] && py > z.r[1] && px < z.r[2] && py < z.r[3]);
                    let k2 = own[job.wide][q];
                    if via_ok && in_zone && (k2 == FREE || k2 == job.net) {
                        let base = if down { 1.0 } else { 14.0 };
                        let nd = d + base * (1.0 + hist[q] + hist[cu]) * (1.0 + pres * (occ[2][y * w + x].max(occ[2][n + y * w + x])) as f32);
                        if nd < dist[q] {
                            dist[q] = nd;
                            from[q] = c;
                            touched.push(q as u32);
                            heap.push(Item(nd + ahead(q), q as u32));
                        }
                    }
                }
                let done = goal.is_some();
                if let Some(g) = goal {
                    let mut chain = vec![g];
                    let mut c = g;
                    while from[c as usize] != c {
                        c = from[c as usize];
                        chain.push(c);
                    }
                    tree.extend(chain.iter());
                    left.retain(|&p| p != g);
                    path.push(chain);
                }
                for c in touched {
                    dist[c as usize] = f32::MAX;
                    from[c as usize] = u32::MAX;
                }
                if !done {
                    failed.push(ji);
                    break;
                }
            }
            stamp(&path, job.wide, 1, &mut occ, &discs, w, h, n);
            routes[ji] = path;
        }
        let mut where_bad = vec![];
        // conflicts: remove own stamp, look, put it back
        for ji in 0..jobs.len() {
            stamp(&routes[ji], jobs[ji].wide, -1, &mut occ, &discs, w, h, n);
            let mut hit = None;
            for chain in &routes[ji] {
                for (i, &c) in chain.iter().enumerate() {
                    let c = c as usize;
                    let via = i > 0 && chain[i - 1] as usize / n != c / n;
                    if occ[jobs[ji].wide][c] > 0 || via && occ[2][c] > 0 {
                        hist[c] += 0.4;
                        hit = Some(c);
                    }
                }
            }
            redo[ji] = hit.is_some() || failed.contains(&ji) || round < 2;
            if let Some(c) = hit {
                bad += 1;
                where_bad.push((jobs[ji].net, c / n, x0 + (c % n % w) as f64 * cell, y0 + (c % n / w) as f64 * cell));
            }
            stamp(&routes[ji], jobs[ji].wide, 1, &mut occ, &discs, w, h, n);
        }
        round += 1;
        let done = bad == 0 && failed.is_empty();
        if done || start.elapsed().as_secs_f64() > limit {
            eprintln!("rounds {} seconds {:.1} conflicts {}", round, start.elapsed().as_secs_f64(), bad);
            for q in &where_bad {
                eprintln!("  conflict net {} layer {} at {:.1} {:.1}", q.0, q.1, q.2, q.3);
            }
            for &j in &failed {
                let q = jobs[j].pins[0];
                eprintln!("  no way net {} from {:.1} {:.1}", jobs[j].net, x0 + q.1 as f64 * cell, y0 + q.2 as f64 * cell);
            }
            break;
        }
        pres = (pres * 1.15).min(60.0);
    }
    for (ji, path) in routes.iter().enumerate() {
        for chain in path {
            let p: Vec<(usize, i64, i64)> = chain.iter().map(|&c| (c as usize / n, (c as usize % n % w) as i64, (c as usize % n / w) as i64)).collect();
            let mut i = 0;
            while i + 1 < p.len() {
                let xy = |q: (usize, i64, i64)| format!("{:.3} {:.3}", x0 + q.1 as f64 * cell, y0 + q.2 as f64 * cell);
                if p[i].0 != p[i + 1].0 {
                    println!("V {} {}", jobs[ji].net, xy(p[i]));
                    i += 1;
                    continue;
                }
                let step = (p[i + 1].1 - p[i].1, p[i + 1].2 - p[i].2);
                let mut j = i + 1;
                while j + 1 < p.len() && p[j + 1].0 == p[i].0 && (p[j + 1].1 - p[j].1, p[j + 1].2 - p[j].2) == step {
                    j += 1;
                }
                println!("T {} {} {} {} {}", jobs[ji].net, jobs[ji].wide, p[i].0, xy(p[i]), xy(p[j]));
                i = j;
            }
        }
    }
}

#[allow(clippy::too_many_arguments)]
fn stamp(path: &Path, wide: usize, add: i16, occ: &mut [Vec<i16>], discs: &[Vec<Vec<(i32, i32)>>], w: usize, h: usize, n: usize) {
    for chain in path {
        for (i, &c) in chain.iter().enumerate() {
            let c = c as usize;
            let (lay, y, x) = (c / n, (c % n / w) as i32, (c % n % w) as i32);
            let mut put = |a: usize, b: usize, l: usize| {
                for &(dx, dy) in &discs[a][b] {
                    let (px, py) = (x + dx, y + dy);
                    if px >= 0 && py >= 0 && px < w as i32 && py < h as i32 {
                        occ[b][l * n + py as usize * w + px as usize] += add;
                    }
                }
            };
            for b in 0..3 {
                put(wide, b, lay);
            }
            if i > 0 && chain[i - 1] as usize / n != lay {
                for b in 0..3 {
                    put(2, b, 0);
                    put(2, b, 1);
                }
            }
        }
    }
}
