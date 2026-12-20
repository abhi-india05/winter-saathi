import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.svg', 'icons/icon-192.svg', 'icons/icon-512.svg', 'audio-processor.js'],
      manifest: false,
      workbox: {
        // Cache only static application shell assets; never cache private API responses,
        // transcripts, audio URLs, tokens, or dashboard health data on shared devices.
        globPatterns: ['**/*.{js,css,html,svg,png,webmanifest}'],
        navigateFallbackDenylist: [/^\/api\//, /^\/elders\//, /^\/alerts\//, /^\/checkins\//],
      },
    }),
  ],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          'react-vendor': ['react', 'react-dom', 'react-router-dom'],
          'query-vendor': ['@tanstack/react-query', 'zod', 'react-hook-form'],
          'charts-vendor': ['recharts'],
          'aws-cognito': ['@aws-sdk/client-cognito-identity-provider'],
          'aws-transcribe': [
            '@aws-sdk/client-transcribe-streaming',
            '@aws-sdk/client-cognito-identity',
            '@aws-sdk/credential-provider-cognito-identity',
          ],
        },
      },
    },
  },
  server: {
    port: 5173,
    host: true,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: true,
  },
});
