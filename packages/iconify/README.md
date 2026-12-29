# Provider Icons for Iconify

[Provider Icons](https://agenticdriver.dev/icons) in [Iconify](https://iconify.design/) format, for Vue, Svelte, Tailwind CSS and other Iconify tools. For React or plain JavaScript, use [`@agenticdriver/provider-icons`](https://www.npmjs.com/package/@agenticdriver/provider-icons).

```sh
npm install @agenticdriver/provider-icons-iconify
```

## Names

| Set | Import from | Colour |
| --- | --- | --- |
| `provider-icons` | `@agenticdriver/provider-icons-iconify` | Follows the text colour |
| `provider-icons-color` | `@agenticdriver/provider-icons-iconify/color` | The brand's own colours |

Icon names are the [library's IDs and aliases](https://agenticdriver.dev/icons), with a suffix for other artwork:

| Suffix | Artwork | Example |
| --- | --- | --- |
| none | Logo | `provider-icons:claude`, `provider-icons-color:claude` |
| `-text` | Wordmark | `provider-icons:claude-text` |
| `-text-cn` | Chinese wordmark | `provider-icons:alibaba-text-cn` |
| `-brand` | Logo with name | `provider-icons-color:ai21-brand` |
| `-light`, `-dark` | Colour logo for a light or dark background | `provider-icons-color:openrouter-dark` |

Each set holds only artwork the brand has: use `provider-icons` where there is no colour logo. Names follow the library's [1.x stability policy](https://github.com/agenticdriver/provider-icons/blob/main/docs/stability.md).

## Vue and Svelte

[unplugin-icons](https://github.com/unplugin/unplugin-icons) bundles only the icons you import:

```sh
npm install --save-dev unplugin-icons
```

```js
// vite.config.js
import {defineConfig} from 'vite';
import vue from '@vitejs/plugin-vue';
import Icons from 'unplugin-icons/vite';
import {ExternalPackageIconLoader} from 'unplugin-icons/loaders';

const name = '@agenticdriver/provider-icons-iconify';

export default defineConfig({
  plugins: [
    vue(), // Svelte: svelte()
    Icons({
      compiler: 'vue3', // Svelte: 'svelte'
      customCollections: {
        'provider-icons': ExternalPackageIconLoader(name)['provider-icons-iconify'],
        'provider-icons-color': ExternalPackageIconLoader([name, 'color']).color,
      },
    }),
  ],
});
```

```vue
<script setup>
import OpenAI from '~icons/provider-icons/openai';
import Claude from '~icons/provider-icons-color/claude';
</script>

<template>
  <OpenAI />
  <Claude aria-label="Claude" role="img" />
</template>
```

```svelte
<script>
  import OpenAI from '~icons/provider-icons/openai';
  import Claude from '~icons/provider-icons-color/claude';
</script>

<OpenAI />
<Claude aria-label="Claude" role="img" />
```

In Svelte, unplugin-icons gives every copy of an icon the same ids. If one copy can be hidden while another shows, use Iconify's component below, which makes them unique.

### Icons chosen at runtime

Iconify's own components take a name, but bundle the whole set. `provider-icons` has every brand:

```vue
<script setup>
import {Icon, addCollection} from '@iconify/vue/offline';
import {icons} from '@agenticdriver/provider-icons-iconify';

addCollection(icons);
defineProps(['provider']);
</script>

<template>
  <Icon :icon="`provider-icons:${provider}`" height="32" />
</template>
```

```svelte
<script>
  import Icon, {addCollection} from '@iconify/svelte/dist/OfflineIcon.svelte';
  import {icons} from '@agenticdriver/provider-icons-iconify';

  addCollection(icons);
  let {provider} = $props();
</script>

<Icon icon={`provider-icons:${provider}`} height="32" />
```

## Tailwind CSS 4

```sh
npm install --save-dev @iconify/tailwind4
```

```css
@import "tailwindcss";
@plugin "@iconify/tailwind4" {
  icon-sets:
    from-json(provider-icons, "./node_modules/@agenticdriver/provider-icons-iconify/icons.json"),
    from-json(provider-icons-color, "./node_modules/@agenticdriver/provider-icons-iconify/color/icons.json");
}
```

```html
<span class="icon-[provider-icons--openai] text-2xl text-sky-600"></span>
<span class="icon-[provider-icons-color--claude] text-2xl"></span>
<span class="icon-[provider-icons-color--openrouter-light] dark:icon-[provider-icons-color--openrouter-dark] text-2xl"></span>
```

Paths start from the folder you run the build in. CSS images cannot see the text colour, so colour logos that partly use it, such as Kimi and AWS, draw that part in black. On dark backgrounds, use `provider-icons` for them.

## License

[MIT](LICENSE). Artwork sources are in [NOTICE](NOTICE) and [licenses](licenses/). Names and logos belong to their owners; inclusion does not imply endorsement.
