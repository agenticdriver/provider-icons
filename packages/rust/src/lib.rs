//! AI provider and product logos as SVG, embedded in your program.
//!
//! ```
//! use provider_icons::{Options, Style};
//!
//! let claude = provider_icons::get("claude").unwrap();
//! assert_eq!(claude.name(), "Claude");
//! assert_eq!(claude.primary_color().unwrap().to_string(), "#D97757");
//!
//! let logo = claude.resolve(Options::new().style(Style::Color)).unwrap();
//! assert!(logo.svg().contains("<svg"));
//! ```
//!
//! [`get`] finds one icon by ID or alias, [`all`] lists every icon and
#![cfg_attr(feature = "search", doc = "[`search`] finds icons by name.")]
#![cfg_attr(not(feature = "search"), doc = "`search` finds icons by name.")]
//!
//! # Features
//!
//! All are on by default. Monochrome icons are always included.
//!
//! | Feature | Adds |
//! | --- | --- |
//! | `color` | Colour versions of the icons |
//! | `text` | Wordmarks |
//! | `brand` | Brand variants |
//! | `search` | The `search` function |
//!
//! Artwork from a feature that is off counts as artwork the brand does not have:
//! colour icons fall back to monochrome, wordmarks and brand variants to `None`.

#![forbid(unsafe_code)]
#![warn(missing_docs)]

#[rustfmt::skip] // generated
mod catalog;
mod color;
#[cfg(feature = "search")]
mod search;

pub use catalog::VERSION;
pub use color::{Color, MonochromeColors, PrimaryColors};
#[cfg(feature = "search")]
pub use search::search;

use catalog::{ICONS, NAMES};

/// What an icon represents. It does not say which APIs a provider supports.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Category {
    /// A model or model family.
    Model,
    /// A company or service that provides models.
    Provider,
    /// An app or tool.
    Application,
}

/// Monochrome or full-colour artwork.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub enum Style {
    /// One ink, drawn in `currentColor`.
    #[default]
    Monochrome,
    /// The brand's own colours.
    Color,
}

/// The kind of artwork.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Artwork {
    /// The logo. Every icon has one.
    #[default]
    Icon,
    /// A variant of the logo published by the brand.
    Brand,
    /// The name as a vector wordmark.
    Text,
    /// The Chinese name as a vector wordmark.
    TextCn,
}

/// The background the artwork sits on.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Theme {
    /// A light background.
    Light,
    /// A dark background.
    Dark,
}

/// Which artwork to use. The default is the monochrome icon.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub struct Options {
    style: Style,
    artwork: Artwork,
    theme: Option<Theme>,
}

impl Options {
    /// The monochrome icon.
    pub const fn new() -> Self {
        Self {
            style: Style::Monochrome,
            artwork: Artwork::Icon,
            theme: None,
        }
    }

    /// Asks for a style. Artwork without a colour version stays monochrome.
    pub const fn style(mut self, style: Style) -> Self {
        self.style = style;
        self
    }

    /// Asks for a kind of artwork.
    pub const fn artwork(mut self, artwork: Artwork) -> Self {
        self.artwork = artwork;
        self
    }

    /// Picks the colour logo made for this background, for brands that publish
    /// one for each. It changes nothing for other brands or monochrome artwork.
    pub const fn theme(mut self, theme: Theme) -> Self {
        self.theme = Some(theme);
        self
    }
}

/// One brand or product and its artwork.
#[derive(Debug)]
pub struct Icon {
    id: &'static str,
    name: &'static str,
    full_name: Option<&'static str>,
    category: Option<Category>,
    company: Option<&'static str>,
    search_terms: &'static [&'static str],
    aliases: &'static [&'static str],
    alternatives: &'static [u16],
    upstream_url: Option<&'static str>,
    primary_color: Option<Color>,
    primary_colors: Option<PrimaryColors>,
    monochrome_colors: MonochromeColors,
    palette: &'static [Color],
    artworks: &'static [Files],
}

/// The files of one kind of artwork.
#[derive(Debug)]
struct Files {
    artwork: Artwork,
    monochrome: File,
    color: Option<File>,
    light: Option<File>,
    dark: Option<File>,
}

/// An SVG, compressed inside one of the embedded blobs.
#[derive(Debug)]
struct File {
    name: &'static str,
    blob: Blob,
    start: usize,
    end: usize,
}

#[derive(Clone, Copy, Debug)]
enum Blob {
    Icon,
    Color,
    Text,
    Brand,
}

impl Blob {
    /// The compressed artwork, or `None` if its feature is off.
    const fn bytes(self) -> Option<&'static [u8]> {
        match self {
            Blob::Icon => Some(include_bytes!("../artwork/icon.bin")),
            #[cfg(feature = "color")]
            Blob::Color => Some(include_bytes!("../artwork/color.bin")),
            #[cfg(feature = "text")]
            Blob::Text => Some(include_bytes!("../artwork/text.bin")),
            #[cfg(feature = "brand")]
            Blob::Brand => Some(include_bytes!("../artwork/brand.bin")),
            #[allow(unreachable_patterns)]
            _ => None,
        }
    }
}

impl File {
    fn compressed(&self) -> Option<&'static [u8]> {
        Some(&self.blob.bytes()?[self.start..self.end])
    }
}

impl Icon {
    /// The stable ID, such as `claude`.
    pub fn id(&self) -> &'static str {
        self.id
    }

    /// The display name.
    pub fn name(&self) -> &'static str {
        self.name
    }

    /// The longer name, where the source has one, such as `Qwen (千问)`.
    pub fn full_name(&self) -> Option<&'static str> {
        self.full_name
    }

    /// The category, if one is recorded.
    pub fn category(&self) -> Option<Category> {
        self.category
    }

    /// The company, if it owns other icons here too.
    pub fn company(&self) -> Option<&'static str> {
        self.company
    }

    /// Other names people search for.
    pub fn search_terms(&self) -> &'static [&'static str] {
        self.search_terms
    }

    /// Other IDs that [`get`] accepts for this icon.
    pub fn aliases(&self) -> &'static [&'static str] {
        self.aliases
    }

    /// Icons of related products, this one included.
    pub fn alternatives(&self) -> impl ExactSizeIterator<Item = &'static Icon> {
        self.alternatives
            .iter()
            .map(|&index| &ICONS[usize::from(index)])
    }

    /// The related product with this exact ID or alias, or `None` if it is unrelated.
    ///
    /// ```
    /// let claude = provider_icons::get("claude").unwrap();
    /// assert_eq!(claude.alternative("claude-code").unwrap().id(), "claudecode");
    /// assert!(claude.alternative("openai").is_none());
    /// ```
    pub fn alternative(&self, name: &str) -> Option<&'static Icon> {
        let index = find(name)?;
        self.alternatives
            .contains(&index)
            .then(|| &ICONS[usize::from(index)])
    }

    /// Where the artwork was taken from.
    pub fn upstream_url(&self) -> Option<&'static str> {
        self.upstream_url
    }

    /// The main brand colour, if a source defines one.
    pub fn primary_color(&self) -> Option<Color> {
        self.primary_color
    }

    /// The main colour on each background, for brands that publish a colour logo
    /// for both.
    pub fn primary_colors(&self) -> Option<PrimaryColors> {
        self.primary_colors
    }

    /// The brand's own black and white for one-colour use.
    pub fn monochrome_colors(&self) -> MonochromeColors {
        self.monochrome_colors
    }

    /// The colours of the logo. Empty when none are known.
    pub fn palette(&self) -> &'static [Color] {
        self.palette
    }

    /// The kinds of artwork this icon has.
    pub fn artworks(&self) -> impl Iterator<Item = Artwork> {
        self.artworks
            .iter()
            .filter(|files| files.monochrome.compressed().is_some())
            .map(|files| files.artwork)
    }

    /// Picks the artwork for these options, or `None` if the icon does not have that
    /// kind. A missing colour version falls back to monochrome of the same kind.
    pub fn resolve(&'static self, options: Options) -> Option<ResolvedIcon> {
        let files = self
            .artworks
            .iter()
            .find(|files| files.artwork == options.artwork)?;
        let pick = |file: &'static File, style| {
            Some(ResolvedIcon {
                icon: self,
                artwork: options.artwork,
                style,
                file: file.name,
                compressed: file.compressed()?,
            })
        };
        if let (Style::Color, Some(color)) = (options.style, &files.color) {
            let themed = match options.theme {
                Some(Theme::Light) => files.light.as_ref(),
                Some(Theme::Dark) => files.dark.as_ref(),
                None => None,
            };
            if let Some(resolved) = pick(themed.unwrap_or(color), Style::Color) {
                return Some(resolved);
            }
        }
        pick(&files.monochrome, Style::Monochrome)
    }
}

/// Artwork picked by [`resolve`] or [`Icon::resolve`].
#[derive(Clone, Copy, Debug)]
pub struct ResolvedIcon {
    icon: &'static Icon,
    artwork: Artwork,
    style: Style,
    file: &'static str,
    compressed: &'static [u8],
}

impl ResolvedIcon {
    /// The icon this artwork belongs to.
    pub fn icon(&self) -> &'static Icon {
        self.icon
    }

    /// The kind of artwork.
    pub fn artwork(&self) -> Artwork {
        self.artwork
    }

    /// The style found, which is monochrome when there is no colour version.
    pub fn style(&self) -> Style {
        self.style
    }

    /// The file name in the catalogue, such as `claude-color.svg`. It is unique, so
    /// it works as a cache key.
    pub fn file(&self) -> &'static str {
        self.file
    }

    /// The SVG source, unchanged from the catalogue. Each call decompresses it.
    ///
    /// Monochrome artwork uses `currentColor`, which most renderers outside a
    /// browser draw black. Use [`svg_with_color`](Self::svg_with_color) there.
    pub fn svg(&self) -> String {
        let bytes = miniz_oxide::inflate::decompress_to_vec(self.compressed)
            .expect("embedded artwork is valid");
        String::from_utf8(bytes).expect("embedded artwork is UTF-8")
    }

    /// The SVG source with monochrome artwork drawn in `color`.
    ///
    /// Colour artwork is unchanged, as are the few monochrome logos drawn with
    /// fixed colours.
    pub fn svg_with_color(&self, color: Color) -> String {
        let mut svg = self.svg();
        if self.style == Style::Monochrome {
            let tag = "<svg";
            let root = svg.find(tag).expect("embedded artwork is SVG");
            svg.insert_str(root + tag.len(), &format!(" color=\"{color}\""));
        }
        svg
    }
}

fn find(name: &str) -> Option<u16> {
    NAMES
        .binary_search_by_key(&name, |&(key, _)| key)
        .ok()
        .map(|position| NAMES[position].1)
}

/// The icon with this ID or alias, ignoring case.
///
/// ```
/// assert_eq!(provider_icons::get("ChatGPT").unwrap().id(), "openai");
/// assert!(provider_icons::get("not a provider").is_none());
/// ```
pub fn get(name: &str) -> Option<&'static Icon> {
    find(&name.to_lowercase()).map(|index| &ICONS[usize::from(index)])
}

/// Every icon, in catalogue order.
pub fn all() -> &'static [Icon] {
    &ICONS
}

/// Finds an icon by ID or alias and picks its artwork. The same as [`get`] followed by
/// [`Icon::resolve`].
pub fn resolve(name: &str, options: Options) -> Option<ResolvedIcon> {
    get(name)?.resolve(options)
}

/// The SVG source for an ID or alias. The same as [`resolve`] followed by
/// [`ResolvedIcon::svg`].
///
/// ```
/// use provider_icons::{Artwork, Options};
///
/// let logo = provider_icons::svg("claude", Options::new()).unwrap();
/// assert!(logo.contains("currentColor"));
/// assert!(provider_icons::svg("claude", Options::new().artwork(Artwork::TextCn)).is_none());
/// ```
pub fn svg(name: &str, options: Options) -> Option<String> {
    resolve(name, options).map(|resolved| resolved.svg())
}

/// Runs the examples in the README.
#[cfg(all(doctest, feature = "color", feature = "search"))]
#[doc = include_str!("../README.md")]
struct Readme;
