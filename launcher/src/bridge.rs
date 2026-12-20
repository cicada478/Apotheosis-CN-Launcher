use anyhow::{Context, Result};
use async_channel::{Receiver, Sender};
use serde_json::Value;
use std::{
    io::{BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    process::{Command, Stdio},
    thread,
};

pub fn open(script: &'static str) -> Result<(Sender<Value>, Receiver<Value>)> {
    let mut child = Command::new("python.exe")
        .args(["-X", "utf8", "-u"])
        .arg(std::path::Path::new("app").join(script))
        .creation_flags(0x08000000)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .context("无法启动 Python 接口，请检查 PATH 中的 python.exe")?;
    let mut input = child.stdin.take().unwrap();
    let mut output = BufReader::new(child.stdout.take().unwrap());
    let (tx, requests) = async_channel::unbounded::<Value>();
    let (responses, rx) = async_channel::unbounded();
    thread::spawn(move || {
        while let Ok(request) = requests.recv_blocking() {
            let mut exchange = || -> Result<Value> {
                writeln!(input, "{request}")?;
                input.flush()?;
                let mut line = String::new();
                output.read_line(&mut line)?;
                Ok(serde_json::from_str(&line)?)
            };
            let Ok(response) = exchange() else { break };
            if responses.send_blocking(response).is_err() {
                break;
            }
        }
        drop(input);
        let _ = child.wait();
    });
    Ok((tx, rx))
}
