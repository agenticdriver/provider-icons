use std::sync::OnceLock;

use unicode_normalization::{char::is_combining_mark, UnicodeNormalization};

use crate::catalog::{BY_NAME, ICONS};
use crate::Icon;

struct Entry {
    icon: &'static Icon,
    /// Normalised names. A search for one of them ranks this icon first.
    names: Vec<String>,
    /// The names and the company, separated by spaces.
    text: String,
    /// `text` without spaces.
    compact: String,
}

/// Whether `c` belongs in a word. Unlike `char::is_alphanumeric`, this leaves out emoji
/// such as 🅰, which Unicode calls alphabetic but not letters.
fn is_word(c: char) -> bool {
    c.is_alphanumeric() && !matches!(c, '\u{1F130}'..='\u{1F189}')
}

/// Lowercase words without accents, split at punctuation and `camelCase`.
fn normalize(value: &str) -> String {
    let mut spaced = String::with_capacity(value.len());
    let mut previous = ' ';
    for c in value.chars() {
        if c.is_ascii_uppercase() && (previous.is_ascii_lowercase() || previous.is_ascii_digit()) {
            spaced.push(' ');
        }
        spaced.push(c);
        previous = c;
    }
    let plain: String = spaced.nfkd().filter(|&c| !is_combining_mark(c)).collect();
    plain
        .to_lowercase()
        .split(|c| !is_word(c))
        .filter(|word| !word.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

/// Every icon, sorted by display name.
fn index() -> &'static [Entry] {
    static INDEX: OnceLock<Vec<Entry>> = OnceLock::new();
    INDEX.get_or_init(|| {
        BY_NAME
            .iter()
            .map(|&position| {
                let icon = &ICONS[usize::from(position)];
                let names: Vec<_> = [icon.id, icon.name]
                    .iter()
                    .chain(icon.search_terms)
                    .chain(icon.aliases)
                    .map(|name| normalize(name))
                    .collect();
                let company = normalize(icon.company.unwrap_or_default());
                let text = format!("{} {company}", names.join(" "));
                let compact = text.replace(' ', "");
                Entry {
                    icon,
                    names,
                    text,
                    compact,
                }
            })
            .collect()
    })
}

/// Finds icons by ID, name, alias, search term or company.
///
/// Case, accents and punctuation do not matter. Exact names come first, then icons in
/// order of name. An empty query returns every icon.
///
/// ```
/// use provider_icons::Category;
///
/// assert_eq!(provider_icons::search("千问")[0].id(), "qwen");
///
/// let apps = provider_icons::search("claude")
///     .into_iter()
///     .filter(|icon| icon.category() == Some(Category::Application));
/// assert!(apps.count() > 0);
/// ```
pub fn search(query: &str) -> Vec<&'static Icon> {
    let query = normalize(query);
    let compact = query.replace(' ', "");
    let mut found: Vec<_> = index()
        .iter()
        .filter(|entry| {
            query
                .split_whitespace()
                .all(|term| entry.text.contains(term))
                || entry.compact.contains(&compact)
        })
        .collect();
    found.sort_by_key(|entry| !entry.names.contains(&query));
    found.into_iter().map(|entry| entry.icon).collect()
}
