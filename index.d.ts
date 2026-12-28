export type IconStyle = 'monochrome' | 'color';
export type IconArtwork = 'icon' | 'brand' | 'text' | 'text-cn';
export type IconCategory = 'model' | 'provider' | 'application';
/** `black` for light backgrounds, `white` for dark ones. */
export type IconInk = 'black' | 'white';
/** Background a colour logo sits on. */
export type IconTheme = 'light' | 'dark';
/** The single-colour black and/or white a brand publishes, as #RRGGBB; an absent ink is pure. */
export interface MonochromeColours { readonly black?: string; readonly white?: string }
export interface IconOptions { style?: IconStyle; /** Picks the colour logo made for that background, where a brand publishes both. */ theme?: IconTheme; variant?: string; artwork?: IconArtwork }
export interface IconArtworkFiles { readonly monochrome: string; readonly color?: string; }
export interface ProviderIconTheme { readonly primaryColour: string | undefined; readonly colourTheme: readonly string[]; readonly colorPrimary: string | undefined; readonly colorTheme: readonly string[]; readonly monochromeColours?: MonochromeColours; /** Main colour on each background, for brands that publish a colour logo for both. */ readonly primaryColours?: Readonly<Record<IconTheme, string>> }
export interface ProviderIconEntry extends IconArtworkFiles, ProviderIconTheme { /** Colour file for each background, by artwork; its `color` file is always one of them. */ readonly colorThemes?: Readonly<Partial<Record<IconArtwork, Readonly<Record<IconTheme, string>>>>>; readonly name: string; readonly fullName?: string; /** Who owns or makes it, where the catalogue has more than one icon from them. */ readonly company?: string; readonly category?: IconCategory; readonly searchTerms: readonly string[]; readonly upstreamUrl?: string; readonly alternatives: readonly string[]; readonly artworks?: Readonly<Partial<Record<Exclude<IconArtwork, 'icon'>, IconArtworkFiles>>> }
export interface ResolvedIcon { id: string; name: string; file: string; style: IconStyle; requestedStyle: IconStyle; artwork: IconArtwork; alternatives: string[] }
export const providerIconVersion: string;
export const providerIcons: Readonly<Record<string, ProviderIconEntry>>;
export const providerAliases: Readonly<Record<string, string>>;
export const PROVIDER_ICON_FILES: Readonly<Record<string, string>>;
export function resolveProviderIcon(provider: string, options?: IconOptions): ResolvedIcon | undefined;
export const providerIconComponentNames: Readonly<Record<string, string>>;
export function providerIconTheme(provider: string): ProviderIconTheme | undefined;
export const providerIconCategories: readonly IconCategory[];
export function searchProviderIcons(query?: string, options?: {category?: IconCategory | 'other'}): Readonly<ProviderIconEntry & {id: string}>[];
