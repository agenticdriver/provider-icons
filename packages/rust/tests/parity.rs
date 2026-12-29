//! Compares the crate with the JavaScript library and the artwork in this repository.
//! It needs Node and the repository, so it is not part of the published crate.
#![cfg(all(
    feature = "color",
    feature = "text",
    feature = "brand",
    feature = "search"
))]

use std::collections::HashMap;
use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::sync::OnceLock;

use provider_icons::{Artwork, Category, Color, Icon, Options, Style, Theme};

fn repository() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../..")
        .canonicalize()
        .unwrap()
}

/// The fields of every case of one kind.
fn cases<const N: usize>(kind: &str) -> Vec<[&'static str; N]> {
    static OUTPUT: OnceLock<String> = OnceLock::new();
    let output = OUTPUT.get_or_init(|| {
        let output = Command::new("node")
            .arg(repository().join("packages/rust/tests/parity.mjs"))
            .arg(repository())
            .output()
            .expect("Node runs");
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        String::from_utf8(output.stdout).unwrap()
    });
    let found: Vec<_> = output
        .lines()
        .filter_map(|line| line.strip_prefix(kind)?.strip_prefix('\t'))
        .map(|line| line.split('\t').collect::<Vec<_>>().try_into().unwrap())
        .collect();
    assert!(!found.is_empty(), "no {kind} cases");
    found
}

fn artwork_name(artwork: Artwork) -> &'static str {
    match artwork {
        Artwork::Icon => "icon",
        Artwork::Brand => "brand",
        Artwork::Text => "text",
        Artwork::TextCn => "text-cn",
        other => panic!("{other:?} is not tested"),
    }
}

fn ids(icons: impl IntoIterator<Item = &'static Icon>) -> String {
    icons
        .into_iter()
        .map(Icon::id)
        .collect::<Vec<_>>()
        .join("|")
}

#[test]
fn version_matches() {
    assert_eq!(cases("version"), [[provider_icons::VERSION]]);
    assert_eq!(provider_icons::VERSION, env!("CARGO_PKG_VERSION"));
}

#[test]
fn metadata_matches() {
    let color = |color: Option<Color>| color.map(|color| color.to_string()).unwrap_or_default();
    let actual: Vec<_> = provider_icons::all()
        .iter()
        .map(|icon| {
            let category = match icon.category() {
                Some(Category::Model) => "model",
                Some(Category::Provider) => "provider",
                Some(Category::Application) => "application",
                Some(other) => panic!("{other:?} is not tested"),
                None => "",
            };
            let palette: Vec<_> = icon.palette().iter().map(Color::to_string).collect();
            let mut artworks: Vec<_> = icon.artworks().map(artwork_name).collect();
            artworks.sort_unstable();
            [
                icon.id().to_owned(),
                icon.name().to_owned(),
                icon.full_name().unwrap_or_default().to_owned(),
                category.to_owned(),
                icon.company().unwrap_or_default().to_owned(),
                icon.upstream_url().unwrap_or_default().to_owned(),
                color(icon.primary_color()),
                palette.join("|"),
                color(icon.primary_colors().map(|colors| colors.light)),
                color(icon.primary_colors().map(|colors| colors.dark)),
                color(icon.monochrome_colors().black),
                color(icon.monochrome_colors().white),
                icon.search_terms().join("|"),
                icon.aliases().join("|"),
                ids(icon.alternatives()),
                artworks.join("|"),
            ]
        })
        .collect();
    let expected = cases::<16>("icon");
    assert_eq!(actual.len(), expected.len());
    for (actual, expected) in actual.iter().zip(&expected) {
        assert_eq!(actual, expected);
    }
}

#[test]
fn resolved_artwork_matches() {
    let mut svgs = HashMap::new();
    for case in cases::<11>("resolve") {
        let [provider, has_variant, variant, style, artwork, theme, expected @ ..] = case;
        let mut options = Options::new();
        options = match style {
            "" => options,
            "monochrome" => options.style(Style::Monochrome),
            "color" => options.style(Style::Color),
            other => panic!("unknown style {other}"),
        };
        options = match artwork {
            "" => options,
            "icon" => options.artwork(Artwork::Icon),
            "brand" => options.artwork(Artwork::Brand),
            "text" => options.artwork(Artwork::Text),
            "text-cn" => options.artwork(Artwork::TextCn),
            other => panic!("unknown artwork {other}"),
        };
        options = match theme {
            "" => options,
            "light" => options.theme(Theme::Light),
            "dark" => options.theme(Theme::Dark),
            other => panic!("unknown theme {other}"),
        };
        let resolved = if has_variant.is_empty() {
            provider_icons::resolve(provider, options)
        } else {
            provider_icons::get(provider)
                .and_then(|icon| icon.alternative(variant))
                .and_then(|icon| icon.resolve(options))
        };
        let actual = resolved.map_or([""; 5], |resolved| {
            let style = match resolved.style() {
                Style::Monochrome => "monochrome",
                Style::Color => "color",
            };
            let icon = resolved.icon();
            let artwork = artwork_name(resolved.artwork());
            [icon.id(), icon.name(), resolved.file(), style, artwork]
        });
        assert_eq!(actual, expected, "{case:?}");
        if let Some(resolved) = resolved {
            svgs.entry(resolved.file()).or_insert(resolved);
        }
    }

    // Every file in assets/ is reachable, and its bytes are unchanged.
    let assets = repository().join("assets");
    assert_eq!(svgs.len(), fs::read_dir(&assets).unwrap().count());
    for (file, resolved) in svgs {
        let expected = fs::read_to_string(assets.join(file)).unwrap();
        assert!(resolved.svg() == expected, "{file} differs from assets/");
    }
}

#[test]
fn search_matches() {
    for [query, expected] in cases("search") {
        assert_eq!(ids(provider_icons::search(query)), expected, "{query:?}");
    }
}
