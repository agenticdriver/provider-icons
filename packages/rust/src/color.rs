use std::fmt;

/// An opaque sRGB colour. It displays as `#RRGGBB`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct Color {
    /// Red.
    pub r: u8,
    /// Green.
    pub g: u8,
    /// Blue.
    pub b: u8,
}

impl Color {
    /// `#000000`
    pub const BLACK: Self = Self::new(0, 0, 0);
    /// `#FFFFFF`
    pub const WHITE: Self = Self::new(255, 255, 255);

    /// A colour from its red, green and blue parts.
    pub const fn new(r: u8, g: u8, b: u8) -> Self {
        Self { r, g, b }
    }
}

impl fmt::Display for Color {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "#{:02X}{:02X}{:02X}", self.r, self.g, self.b)
    }
}

/// A brand's main colour on each background.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct PrimaryColors {
    /// On a light background.
    pub light: Color,
    /// On a dark background.
    pub dark: Color,
}

/// The inks a brand publishes for one-colour use. Where one is missing, use pure
/// black or white.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct MonochromeColors {
    /// For light backgrounds.
    pub black: Option<Color>,
    /// For dark backgrounds.
    pub white: Option<Color>,
}
