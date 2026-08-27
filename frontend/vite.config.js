import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [{
    name: 'module-app-entry',
    transformIndexHtml(html) {
      return html.replace(
        '<script src="app.js"></script>',
        '<script type="module" src="/app.js"></script>',
      );
    },
  }],
});
