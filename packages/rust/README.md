# provider-icons

AI provider and product logos for Rust apps: monochrome and colour icons, wordmarks,
brand colours and search. The SVGs are embedded in your program, so nothing is
downloaded.

[Browse the icons](https://agenticdriver.dev/icons) ·
[API](https://docs.rs/provider-icons)

```sh
cargo add provider-icons
```

```rust
use provider_icons::{Options, Style, Theme};

let options = Options::new().style(Style::Color).theme(Theme::Dark);
let svg: String = provider_icons::svg("openrouter", options).unwrap();

let claude = provider_icons::get("claude").unwrap();
assert_eq!(claude.primary_color().unwrap().to_string(), "#D97757");

assert_eq!(provider_icons::search("千问")[0].id(), "qwen");
```

Unknown icons and missing artwork return `None`. An icon without a colour version
falls back to monochrome.

## egui

This shows a provider's logo beside its name, following the app's light or dark
theme.

```sh
cargo add eframe@0.38
cargo add egui_extras@0.38 --features svg
```

```rust,ignore
use eframe::egui;
use provider_icons::{Color, Options, Style, Theme};

fn provider_label(ui: &mut egui::Ui, provider: &str) {
    let theme = if ui.visuals().dark_mode { Theme::Dark } else { Theme::Light };
    let options = Options::new().style(Style::Color).theme(theme);
    let Some(logo) = provider_icons::resolve(provider, options) else {
        ui.label(provider);
        return;
    };

    // Logos without a colour version take the colour of the text.
    let [r, g, b, _] = ui.visuals().text_color().to_array();
    let ink = Color::new(r, g, b);
    let uri = format!("bytes://{r}-{g}-{b}/{}", logo.file());
    let image = egui::Image::from_bytes(uri, logo.svg_with_color(ink).into_bytes());

    ui.horizontal(|ui| {
        ui.add(image.fit_to_exact_size(egui::vec2(20.0, 20.0)));
        ui.label(logo.icon().name());
    });
}

fn main() -> eframe::Result {
    eframe::run_native(
        "Providers",
        eframe::NativeOptions::default(),
        Box::new(|cc| {
            egui_extras::install_image_loaders(&cc.egui_ctx);
            Ok(Box::new(App))
        }),
    )
}

struct App;

impl eframe::App for App {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        egui::CentralPanel::default().show(ui, |ui| {
            for provider in ["claude", "openai", "openrouter", "my own server"] {
                provider_label(ui, provider);
            }
        });
    }
}
```

In a web view, such as Tauri's, use the SVG as an `<img>` source. Several inline
SVGs on one page can clash, because their element IDs may be the same.

## Smaller programs

The artwork is compressed. Turn off what you do not need:

```toml
provider-icons = { version = "1", default-features = false, features = ["color"] }
```

`color`, `text` (wordmarks), `brand` (brand variants) and `search` are on by default.
Monochrome icons are always included.

## Licence

MIT. `NOTICE` and `licenses/` credit the sources of the artwork. Names and logos are
trademarks of their owners.
