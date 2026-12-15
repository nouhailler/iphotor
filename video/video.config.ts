// Configuration video-studio d'iphotor.
// iphotor est une application de bureau (Python / Tkinter), pas une page web : video/capture/capturer.py
// pilote la vraie application avec sa photothèque de démonstration générée, et produit video/rejoueur/
// (écrans réels + cibles data-demo-id), que video-studio filme. Pour refaire les écrans après une
// évolution d'iphotor : python3 video/capture/capturer.py
import tutoriel from './scenarios/tutoriel-fr'

export default ({
  name: 'iphotor',
  app: { build: 'python3 video/capture/capturer.py --si-absent', staticDir: 'video/rejoueur', port: 4391 },
  driver: { type: 'runtime' },
  layout: 'desktop',
  capture: { viewport: { width: 1360, height: 850 }, deviceScaleFactor: 1, colorScheme: 'light', jpegQuality: 95 },
  output: { timeoutMs: 240000 },
  scenarios: [tutoriel],
  validation: { sourceDirs: ['video/rejoueur'] },
  theme: {
    brand: 'iphotor',
    logo: 'assets/logo.svg',
    // Aucune adresse de site ni de dépôt dans la vidéo.
    colors: {
      bg: '#0b111c', bgTop: '#17315c', bgMid: '#0f1b30', surface: '#131c2b',
      accent: '#4f8df0', accentLight: '#9cc0fa', accentDark: '#2f6fd6',
      accentSoft: 'rgba(79,141,240,0.14)', accentLine: 'rgba(79,141,240,0.36)', accentInk: '#ffffff',
      glowA: 'rgba(79,141,240,.18)', glowB: 'rgba(255,205,110,.10)',
    },
    labels: { chapter: 'Chapitre', tutorial: 'Tutoriel', intro: 'Introduction', outro: 'Conclusion' },
  },
  pronunciations: {
    fr: [
      [/\biPhoto\b/g, 'aïe photo'],
      [/\bMac\b/g, 'Mak'],
      [/\bGPS\b/g, 'G P S'],
      [/\bCSV\b/g, 'C S V'],
      [/\bJSON\b/g, 'djézonne'],
      [/\bHTML\b/g, 'H T M L'],
      [/\bISO\b/g, 'izo'],
      [/\bDebian\b/g, 'Débiane'],
    ],
  },
})
