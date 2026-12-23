use crate::bridge;
use anyhow::{Context, Result, bail};
use std::{ffi::OsString, os::windows::ffi::OsStringExt, path::Path};
use windows_sys::{
    Win32::UI::{
        Controls::Dialogs::*,
        WindowsAndMessaging::{MB_ICONERROR, MessageBoxW},
    },
    core::w,
};

pub fn show_error(message: &str) {
    let text: Vec<_> = message.encode_utf16().chain([0]).collect();
    unsafe {
        MessageBoxW(
            std::ptr::null_mut(),
            text.as_ptr(),
            w!("Apotheosis · 启动失败"),
            MB_ICONERROR,
        );
    }
}

fn choose_game() -> Result<Option<OsString>> {
    let mut path = vec![0u16; 32768];
    let mut dialog = OPENFILENAMEW {
        lStructSize: size_of::<OPENFILENAMEW>() as u32,
        lpstrTitle: w!("未找到游戏，请在 SlayTheSpire 目录选择 desktop-1.0.jar"),
        lpstrFilter: w!("杀戮尖塔 (desktop-1.0.jar)\0desktop-1.0.jar\0"),
        lpstrFile: path.as_mut_ptr(),
        nMaxFile: path.len() as u32,
        Flags: OFN_FILEMUSTEXIST | OFN_NOCHANGEDIR | OFN_EXPLORER,
        ..Default::default()
    };
    // The dialog borrows the buffer only until GetOpenFileNameW returns.
    if unsafe { GetOpenFileNameW(&mut dialog) } == 0 {
        let code = unsafe { CommDlgExtendedError() };
        if code != 0 {
            bail!("无法打开游戏文件选择框（{code}）");
        }
        return Ok(None); // Cancelled
    }
    let end = path.iter().position(|&c| c == 0).context("游戏路径过长")?;
    Ok(Some(OsString::from_wide(&path[..end])))
}

pub fn prepare() -> Result<bool> {
    if !Path::new("runtime").is_dir() && !Path::new("app/portable.py").exists() {
        return Ok(true);
    }
    if !Path::new("runtime/python.exe").is_file() || !Path::new("app/portable.py").is_file() {
        bail!("便携包不完整。请将整个 ZIP 解压到新文件夹，再从中打开启动器。");
    }
    let mut check = bridge::python()?;
    check.arg("app/portable.py");
    let mut result = check
        .output()
        .context("无法启动内置 Python，请重新完整解压便携包")?;
    if result.status.code() == Some(3) {
        let Some(path) = choose_game()? else {
            return Ok(false);
        };
        result = check.arg(path).output()?;
    }
    if !result.status.success() {
        let error = String::from_utf8_lossy(&result.stderr);
        bail!(
            "环境检查失败。请确认已完整解压到可写目录。\n\n{}",
            error.trim()
        );
    }
    Ok(true)
}
