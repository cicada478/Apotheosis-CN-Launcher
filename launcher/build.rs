use image::{
    ExtendedColorType, RgbaImage,
    codecs::ico::{IcoEncoder, IcoFrame},
    imageops,
};
use resvg::{tiny_skia, usvg};
use std::{env, fs, path::PathBuf, process::Command};

fn render_icon(tree: &usvg::Tree, size: u32) -> RgbaImage {
    // Supersample in premultiplied RGBA so transparent edges have no dark halo.
    let side = size * 4;
    let scale = side as f32 / tree.size().width();
    let mut canvas = tiny_skia::Pixmap::new(side, side).unwrap();
    resvg::render(
        tree,
        tiny_skia::Transform::from_scale(scale, scale),
        &mut canvas.as_mut(),
    );
    let rendered = RgbaImage::from_raw(side, side, canvas.take()).unwrap();
    let mut icon = imageops::thumbnail(&rendered, size, size);
    for pixel in icon.pixels_mut() {
        let alpha = u32::from(pixel[3]);
        if alpha != 0 {
            for c in &mut pixel.0[..3] {
                *c = ((u32::from(*c) * 255 + alpha / 2) / alpha).min(255) as u8;
            }
        }
    }
    icon
}

fn artwork(path: &str) -> usvg::Tree {
    println!("cargo:rerun-if-changed={path}");
    let svg = fs::read(path).expect("missing launcher artwork");
    let tree = usvg::Tree::from_data(&svg, &usvg::Options::default()).expect("invalid icon SVG");
    assert_eq!(
        tree.size().width(),
        tree.size().height(),
        "icon must be square"
    );
    tree
}

fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    let full = artwork("assets/apotheosis.svg");
    let compact = artwork("assets/apotheosis-small.svg");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let mut frames = Vec::new();
    for n in [16, 20, 24, 32, 40, 48, 64, 96, 128, 256] {
        let scaled = render_icon(if n <= 32 { &compact } else { &full }, n);
        frames.push(IcoFrame::as_png(scaled.as_raw(), n, n, ExtendedColorType::Rgba8).unwrap());
    }
    IcoEncoder::new(fs::File::create(out.join("launcher.ico")).unwrap())
        .encode_images(&frames)
        .unwrap();
    // GPUI on Windows loads the icon group with resource identifier 1.
    fs::write(out.join("launcher.rc"), "1 ICON \"launcher.ico\"\r\n").unwrap();
    let sdk = PathBuf::from(env::var_os("ProgramFiles(x86)").unwrap()).join(r"Windows Kits\10\bin");
    let rc = fs::read_dir(sdk)
        .unwrap()
        .flatten()
        .map(|entry| entry.path().join(r"x64\rc.exe"))
        .filter(|p| p.is_file())
        .max()
        .expect("Windows SDK rc.exe missing");
    assert!(
        Command::new(rc)
            .current_dir(&out)
            .args(["/nologo", "launcher.rc"])
            .status()
            .unwrap()
            .success()
    );
    println!(
        "cargo:rustc-link-arg={}",
        out.join("launcher.res").display()
    );
}
