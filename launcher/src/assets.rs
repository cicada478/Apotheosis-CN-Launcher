use anyhow::{Context, Result};
use gpui::{App, Image, ImageFormat};
use std::{fs, io::Read, sync::Arc};
use zip::ZipArchive;

pub struct Art {
    pub portrait: Arc<Image>,
    pub panel: Arc<Image>,
    pub icon: Arc<Image>,
    pub confirm: Arc<Image>,
    pub checkbox: Arc<Image>,
    pub fonts: Vec<Vec<u8>>,
}

impl Art {
    pub fn load() -> Result<Self> {
        let config: serde_json::Value = serde_json::from_slice(&fs::read("Apotheosis/game.json")?)?;
        let path = config["game_jar"].as_str().context("game_jar 缺失")?;
        let mut jar = ZipArchive::new(fs::File::open(path).context("无法读取 Steam 游戏资源")?)?;
        let mut read = |name: &str| -> Result<Vec<u8>> {
            let mut data = Vec::new();
            jar.by_name(name)
                .with_context(|| format!("资源缺失 {name}"))?
                .read_to_end(&mut data)?;
            Ok(data)
        };
        let fonts = [
            "font/zhs/SourceHanSerifSC-Medium.otf",
            "font/zhs/SourceHanSerifSC-Bold.otf",
            "font/Kreon-Bold.ttf",
        ]
        .into_iter()
        .map(&mut read)
        .collect::<Result<_>>()?;
        let mut image = |name: &str| -> Result<Arc<Image>> {
            let format = if name.ends_with(".jpg") {
                ImageFormat::Jpeg
            } else {
                ImageFormat::Png
            };
            Ok(Arc::new(Image::from_bytes(format, read(name)?)))
        };
        Ok(Self {
            portrait: image("images/ui/charSelect/ironcladPortrait.jpg")?,
            panel: image("images/ui/option/settingsBackground.png")?,
            icon: image("images/ui/charSelect/ironcladButton.png")?,
            confirm: image("images/ui/topPanel/confirmButton.png")?,
            checkbox: image("images/ui/option/toggleButtonBase.png")?,
            fonts,
        })
    }

    pub fn register(&mut self, cx: &mut App) -> Result<()> {
        cx.text_system()
            .add_fonts(self.fonts.drain(..).map(Into::into).collect())?;
        Ok(())
    }
}

// GPUI requests portraits and map / relic icons by their archive names on demand.
pub struct GameAssets(std::sync::Mutex<ZipArchive<fs::File>>);
impl GameAssets {
    pub fn open() -> Result<Self> {
        let cfg: serde_json::Value = serde_json::from_slice(&fs::read("Apotheosis/game.json")?)?;
        Ok(Self(std::sync::Mutex::new(ZipArchive::new(
            fs::File::open(cfg["game_jar"].as_str().context("game_jar 缺失")?)?,
        )?)))
    }
}
impl gpui::AssetSource for GameAssets {
    fn load(&self, path: &str) -> Result<Option<std::borrow::Cow<'static, [u8]>>> {
        if !path.starts_with("images/") {
            return Ok(None);
        }
        let mut jar = self.0.lock().map_err(|_| anyhow::anyhow!("资源包不可用"))?;
        let mut bytes = vec![];
        jar.by_name(path)?.read_to_end(&mut bytes)?;
        Ok(Some(bytes.into()))
    }
    fn list(&self, _: &str) -> Result<Vec<gpui::SharedString>> {
        Ok(vec![])
    }
}
