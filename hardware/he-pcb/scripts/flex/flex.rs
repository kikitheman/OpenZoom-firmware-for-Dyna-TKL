// How much softer do the flex cuts make the bare board? Thin-plate calculation on a 1.5 mm grid (12-degree-of-freedom rectangles), held at
// the 16 tabs, 1 N pressed on one key after another. Leaves out: switches, plate, holes, solder, copper. So only the ratio means something.
// Input: "S x0 y0 x1 y1" slots, "K x y" keys, "T x side" tabs (side 0 top, 1 bottom), "B x0 y0 x1 y1" board, "C ..." cut-out; all in mm.
use std::io::Read;
const H: f64 = 1.5;

fn invert(mut a: Vec<Vec<f64>>) -> Vec<Vec<f64>> {
    let n = a.len();
    let mut b: Vec<Vec<f64>> = (0..n).map(|i| (0..n).map(|j| if i == j { 1.0 } else { 0.0 }).collect()).collect();
    for i in 0..n {
        let p = (i..n).max_by(|&x, &y| a[x][i].abs().partial_cmp(&a[y][i].abs()).unwrap()).unwrap();
        a.swap(i, p);
        b.swap(i, p);
        let d = a[i][i];
        for j in 0..n { a[i][j] /= d; b[i][j] /= d; }
        for k in 0..n {
            if k != i {
                let f = a[k][i];
                for j in 0..n { let (x, y) = (a[i][j], b[i][j]); a[k][j] -= f * x; b[k][j] -= f * y; }
            }
        }
    }
    b
}

// w = sum of 1 x y x2 xy y2 x3 x2y xy2 y3 x3y xy3; unknowns per corner: w, dw/dx, dw/dy
fn element() -> Vec<Vec<f64>> {
    let mut a = vec![];
    for (x, y) in [(0.0, 0.0), (H, 0.0), (0.0, H), (H, H)] {
        a.push(vec![1.0, x, y, x * x, x * y, y * y, x * x * x, x * x * y, x * y * y, y * y * y, x * x * x * y, x * y * y * y]);
        a.push(vec![0.0, 1.0, 0.0, 2.0 * x, y, 0.0, 3.0 * x * x, 2.0 * x * y, y * y, 0.0, 3.0 * x * x * y, y * y * y]);
        a.push(vec![0.0, 0.0, 1.0, 0.0, x, 2.0 * y, 0.0, x * x, 2.0 * x * y, 3.0 * y * y, x * x * x, 3.0 * x * y * y]);
    }
    let ai = invert(a);
    let (e, nu, t) = (22000.0, 0.15, 1.6f64); // FR4: N/mm2, -, mm
    let d = e * t.powi(3) / 12.0 / (1.0 - nu * nu);
    let mut q = vec![vec![0.0; 12]; 12];
    let g = 0.6f64.sqrt();
    for (px, wx) in [(-g, 5.0 / 9.0), (0.0, 8.0 / 9.0), (g, 5.0 / 9.0)] {
        for (py, wy) in [(-g, 5.0 / 9.0), (0.0, 8.0 / 9.0), (g, 5.0 / 9.0)] {
            let (x, y, w) = ((px + 1.0) * H / 2.0, (py + 1.0) * H / 2.0, wx * wy * H * H / 4.0);
            let xx = [0., 0., 0., 2., 0., 0., 6. * x, 2. * y, 0., 0., 6. * x * y, 0.];
            let yy = [0., 0., 0., 0., 0., 2., 0., 0., 2. * x, 6. * y, 0., 6. * x * y];
            let xy = [0., 0., 0., 0., 2., 0., 0., 4. * x, 4. * y, 0., 6. * x * x, 6. * y * y];
            for i in 0..12 {
                for j in 0..12 {
                    q[i][j] += w * d * (xx[i] * (xx[j] + nu * yy[j]) + yy[i] * (yy[j] + nu * xx[j]) + (1.0 - nu) / 2.0 * xy[i] * xy[j]);
                }
            }
        }
    }
    let mul = |a: &Vec<Vec<f64>>, b: &Vec<Vec<f64>>| -> Vec<Vec<f64>> { (0..12).map(|i| (0..12).map(|j| (0..12).map(|k| a[i][k] * b[k][j]).sum()).collect()).collect() };
    let at: Vec<Vec<f64>> = (0..12).map(|i| (0..12).map(|j| ai[j][i]).collect()).collect();
    mul(&mul(&at, &q), &ai)
}

fn solve(b: &[f64], cuts: &[Vec<f64>], tabs: &[Vec<f64>], keys: &[Vec<f64>]) -> Vec<f64> {
    let (nx, ny) = (((b[2] - b[0]) / H).round() as usize, ((b[3] - b[1]) / H).round() as usize);
    let node = |i: usize, j: usize| i * (ny + 1) + j;
    let n = 3 * (nx + 1) * (ny + 1);
    let bw = 3 * (ny + 2) + 3;
    let mut m = vec![0.0f64; n * bw]; // row i holds columns i-bw+1 ..= i
    let k = element();
    for i in 0..nx {
        for j in 0..ny {
            let (x, y) = (b[0] + (i as f64 + 0.5) * H, b[1] + (j as f64 + 0.5) * H);
            if cuts.iter().any(|c| [(x, c[0], c[2]), (y, c[1], c[3])].iter().all(|&(v, a, b)| (v - (a + b) / 2.0).abs() <= f64::max((b - a) / 2.0, H / 2.0) - 1e-9)) { continue; }
            let c = [node(i, j), node(i + 1, j), node(i, j + 1), node(i + 1, j + 1)];
            for p in 0..12 {
                for q in 0..12 {
                    let (r, s) = (3 * c[p / 3] + p % 3, 3 * c[q / 3] + q % 3);
                    if s <= r { m[r * bw + (bw - 1 + s - r)] += k[p][q]; }
                }
            }
        }
    }
    for t in tabs {
        for i in 0..=nx {
            if (b[0] + i as f64 * H - t[0]).abs() < 2.7 { let r = 3 * node(i, if t[1] == 0.0 { 0 } else { ny }); m[r * bw + bw - 1] += 1e9; }
        }
    }
    for r in 0..n { if m[r * bw + bw - 1] == 0.0 { m[r * bw + bw - 1] = 1.0; } }
    for i in 0..n {
        let lo = (i + 1).saturating_sub(bw);
        for j in lo..=i {
            let l2 = lo.max((j + 1).saturating_sub(bw));
            let (ri, rj) = (i * bw + bw - 1 - i, j * bw + bw - 1 - j);
            let s: f64 = m[ri + l2..ri + j].iter().zip(&m[rj + l2..rj + j]).map(|(a, c)| a * c).sum();
            let v = m[ri + j] - s;
            m[ri + j] = if i == j { assert!(v > 0.0, "loose piece"); v.sqrt() } else { v / m[rj + j] };
        }
    }
    keys.iter().map(|q| {
        let at = 3 * node(((q[0] - b[0]) / H).round() as usize, ((q[1] - b[1]) / H).round() as usize);
        let mut v = vec![0.0; n];
        v[at] = 1.0;
        for i in at..n { // with v = L^-1 e, the deflection under the load is v.v
            let lo = (i + 1).saturating_sub(bw).max(at);
            let ri = i * bw + bw - 1 - i;
            let s: f64 = (lo..i).map(|j| m[ri + j] * v[j]).sum();
            v[i] = (v[i] - s) / m[ri + i];
        }
        v.iter().map(|x| x * x).sum()
    }).collect()
}

fn main() {
    let mut t = String::new();
    std::io::stdin().read_to_string(&mut t).unwrap();
    let get = |c: &str| -> Vec<Vec<f64>> { t.lines().filter(|l| l.starts_with(c)).map(|l| l.split_whitespace().skip(1).map(|v| v.parse().unwrap()).collect()).collect() };
    let (b, keys, tabs, cut, slots) = (get("B")[0].clone(), get("K"), get("T"), get("C"), get("S"));
    let all: Vec<Vec<f64>> = cut.iter().chain(&slots).cloned().collect();
    let (one, two) = std::thread::scope(|s| {
        let a = s.spawn(|| solve(&b, &cut, &tabs, &keys));
        let c = s.spawn(|| solve(&b, &all, &tabs, &keys));
        (a.join().unwrap(), c.join().unwrap())
    });
    for ((k, a), c) in keys.iter().zip(&one).zip(&two) { println!("{:.1} {:.1} {:.5} {:.5} {:.3}", k[0], k[1], a, c, c / a); }
}
