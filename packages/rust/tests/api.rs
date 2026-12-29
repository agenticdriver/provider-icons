//! Checks that need only the crate itself.
use std::collections::HashSet;

use provider_icons::{Artwork, Color, Options, Style, Theme};

fn options(style: Style) -> Options {
    Options::new().style(style)
}

#[test]
fn finds_icons_by_id_and_alias_in_any_case() {
    for name in ["openai", "chatgpt", "OpenAI", "ChatGPT"] {
        assert_eq!(provider_icons::get(name).unwrap().id(), "openai");
    }
    for name in ["", " openai", "no-such-provider"] {
        assert!(provider_icons::get(name).is_none());
    }
}

#[test]
fn all_embedded_artwork_is_svg() {
    let mut files = HashSet::new();
    for icon in provider_icons::all() {
        for artwork in icon.artworks() {
            for style in [Style::Monochrome, Style::Color] {
                for theme in [None, Some(Theme::Light), Some(Theme::Dark)] {
                    let mut options = options(style).artwork(artwork);
                    if let Some(theme) = theme {
                        options = options.theme(theme);
                    }
                    let resolved = icon.resolve(options).unwrap();
                    if files.insert(resolved.file()) {
                        let svg = resolved.svg();
                        assert!(svg.contains("<svg") && svg.trim_end().ends_with("</svg>"));
                    }
                }
            }
        }
    }
    assert!(files.len() >= provider_icons::all().len());
}

#[test]
fn color_is_set_on_the_root_of_monochrome_artwork() {
    for icon in provider_icons::all() {
        let logo = icon.resolve(Options::new()).unwrap();
        let (svg, tinted) = (logo.svg(), logo.svg_with_color(Color::new(0xAB, 0, 1)));
        // Some files have an XML declaration, which must stay first.
        let root = svg.find("<svg").unwrap();
        assert!(tinted[root..].starts_with("<svg color=\"#AB0001\" "));
        assert_eq!(tinted.replacen(" color=\"#AB0001\"", "", 1), svg);
    }
}

#[test]
#[cfg(feature = "color")]
fn color_leaves_color_artwork_unchanged() {
    let logo = provider_icons::resolve("claude", options(Style::Color)).unwrap();
    assert_eq!(logo.style(), Style::Color);
    assert_eq!(logo.svg_with_color(Color::WHITE), logo.svg());
}

#[test]
#[cfg(not(feature = "color"))]
fn color_icons_fall_back_to_monochrome_without_the_feature() {
    let logo = provider_icons::resolve("claude", options(Style::Color)).unwrap();
    assert_eq!(
        (logo.style(), logo.file()),
        (Style::Monochrome, "claude.svg")
    );
}

#[test]
fn wordmarks_and_brand_variants_follow_their_features() {
    for (artwork, enabled) in [
        (Artwork::Icon, true),
        (Artwork::Text, cfg!(feature = "text")),
        (Artwork::TextCn, cfg!(feature = "text")),
        (Artwork::Brand, cfg!(feature = "brand")),
    ] {
        let listed = |icon: &provider_icons::Icon| icon.artworks().any(|found| found == artwork);
        assert_eq!(provider_icons::all().iter().any(listed), enabled);
        for icon in provider_icons::all() {
            for style in [Style::Monochrome, Style::Color] {
                let resolved = icon.resolve(options(style).artwork(artwork));
                assert_eq!(
                    resolved.is_some(),
                    listed(icon),
                    "{} {artwork:?}",
                    icon.id()
                );
            }
        }
    }
}
