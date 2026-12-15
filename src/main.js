/**
 * Titik awal aplikasi web.
 */
import './styles.css';
import { initLanguage } from './i18n/index.js';
import { createAiProvider } from './ai/index.js';
import { startApp } from './ui/app.js';

initLanguage();

// AI hanya aktif jika VITE_AI_ENDPOINT diisi di file .env (lihat docs/AI-INTEGRATION.md).
// Tanpa itu, AI berstatus "belum terhubung" dan tidak menampilkan hasil apa pun.
const aiProvider = createAiProvider({
  endpoint: import.meta.env.VITE_AI_ENDPOINT,
  name: import.meta.env.VITE_AI_NAME || 'AI',
});

startApp({ aiProvider });
