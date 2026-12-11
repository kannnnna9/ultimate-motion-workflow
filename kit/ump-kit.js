/* UMP v2.3 Multi-Style Visual Component Kit
 * Deterministic, offline-only, zero external dependencies, zero Math.random/Date.now.
 */
(function (global) {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';

  var SAFE_ZONES = Object.freeze({
    width: 1080,
    height: 1920,
    top: Object.freeze({ x: 0, y: 0, width: 1080, height: 140 }),
    header: Object.freeze({ x: 64, y: 140, width: 952, height: 256 }),
    stage: Object.freeze({
      x: 56, y: 400, width: 968, height: 1020,
      slotA: Object.freeze({ x: 56, y: 400, width: 968, height: 660 }),
      slotB: Object.freeze({ x: 56, y: 1080, width: 968, height: 340 }),
    }),
    subtitle: Object.freeze({ x: 64, y: 1440, width: 952, height: 280 }),
    bottom: Object.freeze({ x: 64, y: 1720, width: 952, height: 200 }),
  });

  var SANS_DISPLAY = "'Montserrat','Inter','Liberation Sans','DejaVu Sans',sans-serif";
  var SANS_BODY = "'Inter','Liberation Sans','DejaVu Sans',sans-serif";
  var SERIF_DISPLAY = "Georgia,'Liberation Serif','DejaVu Serif',serif";
  var MONO_FONT = "'JetBrains Mono','Liberation Mono','DejaVu Sans Mono',monospace";

  var THEMES = {
    'flat-vector': {
      id: 'flat-vector', isDark: false, allowGradients: false, allowShadow: false, steppedFps: 0,
      ground: '#FFF6E9', surface: '#FFFFFF', surface2: '#FFEBD0', ink: '#151433', muted: '#4D4C6E',
      accent: '#2B2BFF', secondary: '#FF5A4E', tertiary: '#FFC62B', border: '#151433',
      radius: 26, stroke: 4, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#2B2BFF', warm: '#FF5A4E', positive: '#1BB884', negative: '#FF5A4E',
        water: '#D9ECFF', land: '#2EE6A8', landHighlight: '#FFC62B', sun: '#FFC62B', neutral: '#4D4C6E',
      },
    },
    'dark-editorial': {
      id: 'dark-editorial', isDark: true, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#101A22', surface: '#172633', surface2: '#203445', ink: '#F2EFE6', muted: '#A9BAC8',
      accent: '#FF7A45', secondary: '#4FB3A9', tertiary: '#F4C05A', border: 'rgba(242,239,230,0.18)',
      radius: 20, stroke: 2, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#5BC0EB', warm: '#FF7A45', positive: '#4FB3A9', negative: '#FF5A4E',
        water: '#132E45', land: '#4FB3A9', landHighlight: '#FF7A45', sun: '#F4C05A', neutral: '#A9BAC8',
      },
    },
    'minimal-explainer': {
      id: 'minimal-explainer', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#F4F0E8', surface: '#FFFFFF', surface2: '#E8E2D5', ink: '#18212B', muted: '#556270',
      accent: '#2D7A78', secondary: '#D96B38', tertiary: '#3A7CA5', border: 'rgba(24,33,43,0.18)',
      radius: 20, stroke: 2, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#2B6CB0', warm: '#D96B38', positive: '#2D7A78', negative: '#C84B31',
        water: '#DCEAF2', land: '#2D7A78', landHighlight: '#D96B38', sun: '#E09F3E', neutral: '#556270',
      },
    },
    'kinetic-bold': {
      id: 'kinetic-bold', isDark: true, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#0B0B0B', surface: '#171717', surface2: '#242424', ink: '#FAF7F0', muted: '#BDB8AC',
      accent: '#FFE500', secondary: '#FF4B2B', tertiary: '#38BDF8', border: '#FFE500',
      radius: 14, stroke: 3, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#38BDF8', warm: '#FF4B2B', positive: '#2EE6A8', negative: '#FF4B2B',
        water: '#141B29', land: '#2EE6A8', landHighlight: '#FFE500', sun: '#FFE500', neutral: '#BDB8AC',
      },
    },
    'halftone-dossier': {
      id: 'halftone-dossier', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#F2E6D0', surface: '#FAF2E4', surface2: '#E7D6B9', ink: '#1A1A2E', muted: '#4C4B63',
      accent: '#E23744', secondary: '#F2C14E', tertiary: '#2E4DA7', border: '#1A1A2E',
      radius: 6, stroke: 3, fontDisplay: SERIF_DISPLAY, fontBody: SANS_BODY, fontMono: "'Courier New',monospace",
      semantic: {
        cold: '#2E4DA7', warm: '#E23744', positive: '#2A7F62', negative: '#E23744',
        water: '#D7E0EB', land: '#3D6B5E', landHighlight: '#E23744', sun: '#F2C14E', neutral: '#4C4B63',
      },
    },
    'bauhaus': {
      id: 'bauhaus', isDark: false, allowGradients: false, allowShadow: false, steppedFps: 0,
      ground: '#F1E9DA', surface: '#FAF5EB', surface2: '#E4D8C1', ink: '#111111', muted: '#4A463E',
      accent: '#E03C31', secondary: '#1E4FA3', tertiary: '#F2B705', border: '#111111',
      radius: 0, stroke: 4, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#1E4FA3', warm: '#E03C31', positive: '#1E4FA3', negative: '#E03C31',
        water: '#D7E2EE', land: '#1E4FA3', landHighlight: '#F2B705', sun: '#F2B705', neutral: '#111111',
      },
    },
    'cyber-hud': {
      id: 'cyber-hud', isDark: true, allowGradients: true, allowShadow: true, steppedFps: 0,
      ground: '#04141A', surface: '#07242E', surface2: '#0B3A48', ink: '#E0FBFF', muted: '#6DD5E6',
      accent: '#00E5FF', secondary: '#FF6A00', tertiary: '#2EE6A8', border: '#00E5FF',
      radius: 6, stroke: 2, fontDisplay: MONO_FONT, fontBody: MONO_FONT, fontMono: MONO_FONT,
      semantic: {
        cold: '#00E5FF', warm: '#FF6A00', positive: '#2EE6A8', negative: '#FF6A00',
        water: '#06222D', land: '#0E5C6B', landHighlight: '#00E5FF', sun: '#FF6A00', neutral: '#6DD5E6',
      },
    },
    'aurora-glass': {
      id: 'aurora-glass', isDark: true, allowGradients: true, allowShadow: true, steppedFps: 0,
      ground: '#070A18', surface: 'rgba(255,255,255,0.08)', surface2: 'rgba(255,255,255,0.14)',
      ink: '#EEF2FF', muted: '#B6C3EB', accent: '#8B7BFF', secondary: '#3FC8E4', tertiary: '#C05BFF',
      border: 'rgba(255,255,255,0.22)', radius: 28, stroke: 1.5,
      fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#3FC8E4', warm: '#FF8A65', positive: '#4FD1C5', negative: '#FF6B8B',
        water: '#121E44', land: '#3FC8E4', landHighlight: '#C05BFF', sun: '#FFD166', neutral: '#B6C3EB',
      },
    },
    'synthwave': {
      id: 'synthwave', isDark: true, allowGradients: true, allowShadow: true, steppedFps: 0,
      ground: '#0A0320', surface: '#190A3A', surface2: '#2D105E', ink: '#F3E9FF', muted: '#C7B2EB',
      accent: '#FF2D95', secondary: '#22D3EE', tertiary: '#FFE066', border: '#22D3EE',
      radius: 16, stroke: 2.5, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#22D3EE', warm: '#FF9F1C', positive: '#22D3EE', negative: '#FF2D95',
        water: '#14083B', land: '#22D3EE', landHighlight: '#FF2D95', sun: '#FFE066', neutral: '#C7B2EB',
      },
    },
    'isometric': {
      id: 'isometric', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#E8E2F5', surface: '#FFFFFF', surface2: '#D8D0EC', ink: '#2A2340', muted: '#5C527A',
      accent: '#FF8A65', secondary: '#4ECDC4', tertiary: '#7B68EE', border: '#2A2340',
      radius: 18, stroke: 3, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#3B9EBF', warm: '#FF8A65', positive: '#4ECDC4', negative: '#E05A47',
        water: '#D7EAF4', land: '#4ECDC4', landHighlight: '#FF8A65', sun: '#FFC857', neutral: '#5C527A',
      },
    },
    'line-art': {
      id: 'line-art', isDark: true, allowGradients: false, allowShadow: false, steppedFps: 0,
      ground: '#0B1320', surface: '#111C2F', surface2: '#182740', ink: '#E9D7A5', muted: '#98A5B8',
      accent: '#E9D7A5', secondary: '#7FB3D5', tertiary: '#E08A63', border: 'rgba(233,215,165,0.45)',
      radius: 16, stroke: 2, fontDisplay: SERIF_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#7FB3D5', warm: '#E08A63', positive: '#6EA89E', negative: '#E08A63',
        water: '#0E192B', land: '#6EA89E', landHighlight: '#E9D7A5', sun: '#E9D7A5', neutral: '#98A5B8',
      },
    },
    'liquid': {
      id: 'liquid', isDark: true, allowGradients: true, allowShadow: true, steppedFps: 0,
      ground: '#241233', surface: '#301644', surface2: '#3F1D5B', ink: '#FFEDD5', muted: '#E3BFE8',
      accent: '#FF7A3D', secondary: '#FF3D8B', tertiary: '#8A4BFF', border: 'rgba(255,237,213,0.24)',
      radius: 32, stroke: 2, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#4CC9F0', warm: '#FF7A3D', positive: '#4CC9F0', negative: '#FF3D8B',
        water: '#1B0D29', land: '#8A4BFF', landHighlight: '#FF7A3D', sun: '#FFD166', neutral: '#E3BFE8',
      },
    },
    'morph': {
      id: 'morph', isDark: true, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#0E0E12', surface: '#191922', surface2: '#242432', ink: '#F3F2EE', muted: '#AEAEB8',
      accent: '#7B5CFF', secondary: '#22C9A6', tertiary: '#FF6B4A', border: 'rgba(243,242,238,0.16)',
      radius: 26, stroke: 2, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#38BDF8', warm: '#FF6B4A', positive: '#22C9A6', negative: '#FF6B4A',
        water: '#151828', land: '#22C9A6', landHighlight: '#7B5CFF', sun: '#FFC857', neutral: '#AEAEB8',
      },
    },
    'paperclip': {
      id: 'paperclip', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#E9EEF2', surface: '#FFFFFF', surface2: '#DCE4EB', ink: '#26313B', muted: '#5C6D7C',
      accent: '#FF5A36', secondary: '#2E6F9E', tertiary: '#F2B705', border: '#FFFFFF',
      radius: 20, stroke: 3, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#2E6F9E', warm: '#FF5A36', positive: '#3B8C75', negative: '#FF5A36',
        water: '#D7E6F0', land: '#3B8C75', landHighlight: '#FF5A36', sun: '#F2B705', neutral: '#5C6D7C',
      },
    },
    'pixel': {
      id: 'pixel', isDark: true, allowGradients: false, allowShadow: true, steppedFps: 12,
      ground: '#0E0A18', surface: '#1A142B', surface2: '#292042', ink: '#F4F1E8', muted: '#A9A2BD',
      accent: '#FF3D7F', secondary: '#00D9C0', tertiary: '#FFC857', border: '#F4F1E8',
      radius: 0, stroke: 4, fontDisplay: MONO_FONT, fontBody: MONO_FONT, fontMono: MONO_FONT,
      semantic: {
        cold: '#00D9C0', warm: '#FF7B39', positive: '#00D9C0', negative: '#FF3D7F',
        water: '#121536', land: '#00D9C0', landHighlight: '#FFC857', sun: '#FFC857', neutral: '#A9A2BD',
      },
    },
    'cel-boil': {
      id: 'cel-boil', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 12,
      ground: '#F2E7D3', surface: '#FFF9EE', surface2: '#E5D6BC', ink: '#1A1512', muted: '#584D44',
      accent: '#E8462F', secondary: '#2B6CB0', tertiary: '#F4B942', border: '#1A1512',
      radius: 14, stroke: 3.5, fontDisplay: SERIF_DISPLAY, fontBody: SERIF_DISPLAY, fontMono: MONO_FONT,
      semantic: {
        cold: '#2B6CB0', warm: '#E8462F', positive: '#4F8A68', negative: '#E8462F',
        water: '#D6E4EC', land: '#4F8A68', landHighlight: '#F4B942', sun: '#F4B942', neutral: '#584D44',
      },
    },
    'collage': {
      id: 'collage', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 12,
      ground: '#E4DAC6', surface: '#F4EEDF', surface2: '#D4C5AA', ink: '#141210', muted: '#524B42',
      accent: '#C1272D', secondary: '#1B3A63', tertiary: '#D99B26', border: '#141210',
      radius: 4, stroke: 3, fontDisplay: SERIF_DISPLAY, fontBody: MONO_FONT, fontMono: MONO_FONT,
      semantic: {
        cold: '#1B3A63', warm: '#C1272D', positive: '#4B7760', negative: '#C1272D',
        water: '#CEDCE6', land: '#4B7760', landHighlight: '#D99B26', sun: '#D99B26', neutral: '#524B42',
      },
    },
    'csw-transit-editorial': {
      id: 'csw-transit-editorial', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#A9D8EC', surface: '#FFFFFF', surface2: '#E6F3F9', ink: '#172B3A', muted: '#456278',
      accent: '#124F8C', secondary: '#E7B93D', tertiary: '#3F7655', border: '#172B3A',
      radius: 18, stroke: 3, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#124F8C', warm: '#D96B27', positive: '#3F7655', negative: '#C84B31',
        water: '#89C3DE', land: '#3F7655', landHighlight: '#E7B93D', sun: '#E7B93D', neutral: '#456278',
      },
    },
    'webgl-3d-stage': {
      id: 'webgl-3d-stage', isDark: true, allowGradients: true, allowShadow: true, steppedFps: 0,
      ground: '#070B14', surface: '#111829', surface2: '#19233B', ink: '#F6F1E7', muted: '#A9B2C7',
      accent: '#FF7A2F', secondary: '#F5B73B', tertiary: '#38BDF8', border: 'rgba(246,241,231,0.2)',
      radius: 22, stroke: 2, fontDisplay: SANS_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#38BDF8', warm: '#FF7A2F', positive: '#2EE6A8', negative: '#FF5A4E',
        water: '#0D1B33', land: '#38BDF8', landHighlight: '#FF7A2F', sun: '#F5B73B', neutral: '#A9B2C7',
      },
    },
    'botanical-paper': {
      id: 'botanical-paper', isDark: false, allowGradients: false, allowShadow: true, steppedFps: 0,
      ground: '#EAE6DA', surface: '#F7F4EC', surface2: '#DCE2D5', ink: '#1D2B24', muted: '#4E6157',
      accent: '#C85A32', secondary: '#3F7655', tertiary: '#D9A441', border: '#1D2B24',
      radius: 18, stroke: 2, fontDisplay: SERIF_DISPLAY, fontBody: SANS_BODY, fontMono: MONO_FONT,
      semantic: {
        cold: '#2F6E7E', warm: '#C85A32', positive: '#3F7655', negative: '#C85A32',
        water: '#CFE1E3', land: '#3F7655', landHighlight: '#C85A32', sun: '#D9A441', neutral: '#4E6157',
      },
    },
  };

  /* ===== Deterministic Math & Animation Helpers ===== */

  function clamp(v, lo, hi) {
    if (lo === undefined) lo = 0;
    if (hi === undefined) hi = 1;
    return Math.max(lo, Math.min(hi, v));
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function invLerp(a, b, v) {
    if (b === a) return v < a ? 0 : 1;
    return clamp((v - a) / (b - a), 0, 1);
  }

  function smoothstep(a, b, x) {
    var t = invLerp(a, b, x);
    return t * t * (3 - 2 * t);
  }

  function easeOutCubic(t) {
    t = clamp(t);
    return 1 - Math.pow(1 - t, 3);
  }

  function easeInOutCubic(t) {
    t = clamp(t);
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  }

  function easeOutBack(t, overshoot) {
    t = clamp(t);
    var c1 = overshoot === undefined ? 1.70158 : overshoot;
    var c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  }

  function stagger(t, index, delay, duration) {
    return clamp((t - index * (delay || 0.08)) / (duration || 0.35), 0, 1);
  }

  function stepTime(t, fps) {
    if (!fps || fps <= 0) return t;
    return Math.floor(t * fps) / fps;
  }

  function sceneEnvelope(t, start, end, fadeIn, fadeOut) {
    var fi = fadeIn === undefined ? 0.25 : fadeIn;
    var fo = fadeOut === undefined ? 0.25 : fadeOut;
    var enter = fi > 0 ? clamp((t - start) / fi, 0, 1) : (t >= start ? 1 : 0);
    var exit = fo > 0 ? clamp((end - t) / fo, 0, 1) : (t < end ? 1 : 0);
    return Math.min(enter, exit);
  }

  function countTo(target, t, start, end, decimals) {
    if (
      arguments.length < 4 ||
      typeof target !== 'number' || !isFinite(target) ||
      typeof t !== 'number' || !isFinite(t) ||
      typeof start !== 'number' || !isFinite(start) ||
      typeof end !== 'number' || !isFinite(end)
    ) {
      throw new Error('UMPKit.anim.countTo(target, t, start, end) requires 4 numeric arguments');
    }
    var p = easeOutCubic(invLerp(start, end, t));
    var val = target * p;
    return decimals ? val.toFixed(decimals) : String(Math.round(val));
  }

  function seededRand(seed) {
    var x = Math.sin((seed + 1) * 12.9898 + 78.233) * 43758.5453;
    return x - Math.floor(x);
  }

  function fx(v) {
    return String(Number(v.toFixed(2)));
  }

  /* ===== DOM & SVG Helpers ===== */

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === 'className') node.className = attrs[k];
        else if (k === 'text') node.textContent = attrs[k];
        else if (k === 'html') node.innerHTML = attrs[k];
        else if (k === 'style' && typeof attrs[k] === 'object') {
          Object.assign(node.style, attrs[k]);
        } else if (attrs[k] !== undefined && attrs[k] !== null) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (children) {
      (Array.isArray(children) ? children : [children]).forEach(function (c) {
        if (c === null || c === undefined) return;
        node.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
      });
    }
    return node;
  }

  function svgEl(tag, attrs, children) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === 'text') node.textContent = attrs[k];
        else if (k === 'className') node.setAttribute('class', String(attrs[k]));
        else if (attrs[k] !== undefined && attrs[k] !== null) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    if (children) {
      (Array.isArray(children) ? children : [children]).forEach(function (c) {
        if (c === null || c === undefined) return;
        node.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
      });
    }
    return node;
  }

  function getTheme(styleId) {
    return THEMES[styleId] || THEMES['dark-editorial'];
  }

  function toneColor(theme, tone) {
    if (!tone) return theme.accent;
    if (tone === 'accent') return theme.accent;
    if (tone === 'secondary') return theme.secondary;
    if (tone === 'tertiary') return theme.tertiary || theme.accent;
    if (tone === 'ink') return theme.ink;
    if (tone === 'muted') return theme.muted;
    if (theme.semantic && theme.semantic[tone]) return theme.semantic[tone];
    return tone;
  }

  /* ===== Initialization & Safe-Zone Shell ===== */

  var _activeTheme = THEMES['dark-editorial'];
  var _progressFill = null;

  function init(styleId, opts) {
    opts = opts || {};
    var theme = getTheme(styleId);
    _activeTheme = theme;
    var root = opts.root || document.querySelector('.ump-canvas') || document.body;
    root.classList.add('ump-canvas');
    root.setAttribute('data-ump-style', theme.id);
    if (opts.debugZones) {
      root.setAttribute('data-safe-zones', 'debug');
    } else {
      root.removeAttribute('data-safe-zones');
    }

    if (!root.querySelector('.ump-backdrop')) {
      root.prepend(el('div', { className: 'ump-backdrop' }));
    }

    if (opts.showProgress !== false && !root.querySelector('.ump-zone-top')) {
      var fill = el('div', { className: 'ump-progress-fill' });
      _progressFill = fill;
      var topBar = el('div', { className: 'ump-zone-top' }, [
        el('div', { className: 'ump-progress-track' }, [fill]),
      ]);
      root.appendChild(topBar);
    } else {
      _progressFill = root.querySelector('.ump-progress-fill');
    }

    if (!root.querySelector('.ump-zone-subtitle')) {
      root.appendChild(el('div', { className: 'ump-zone-subtitle', 'aria-hidden': 'true' }));
    }
    if (!root.querySelector('.ump-zone-bottom')) {
      root.appendChild(el('div', { className: 'ump-zone-bottom', 'aria-hidden': 'true' }));
    }

    if (opts.debugZones && !root.querySelector('.ump-safe-debug')) {
      var dbg = el('div', { className: 'ump-safe-debug' }, [
        el('div', { className: 'ump-safe-box', style: { top: '0px', height: '140px', borderColor: '#38BDF8' }, text: 'ZONE 1: TOP BAR (0–140)' }),
        el('div', { className: 'ump-safe-box', style: { top: '140px', height: '256px', borderColor: '#A78BFA' }, text: 'ZONE 2: HEADER (140–396)' }),
        el('div', { className: 'ump-safe-box', style: { top: '400px', height: '660px', borderColor: '#2EE6A8' }, text: 'ZONE 3A: STAGE HERO (400–1060)' }),
        el('div', { className: 'ump-safe-box', style: { top: '1080px', height: '340px', borderColor: '#FBBF24' }, text: 'ZONE 3B: STAGE SUPPORT (1080–1420)' }),
        el('div', { className: 'ump-safe-box', style: { top: '1440px', height: '280px', borderColor: '#FB7185' }, text: 'ZONE 4: SUBTITLE RESERVED (1440–1720)' }),
        el('div', { className: 'ump-safe-box', style: { top: '1720px', height: '200px', borderColor: '#94A3B8' }, text: 'ZONE 5: BOTTOM CLEARANCE (1720–1920)' }),
      ]);
      root.appendChild(dbg);
    }

    return theme;
  }

  function createScene(opts) {
    opts = opts || {};
    var layout = opts.layout || 'two-slot';
    var hasHeader = opts.header !== false && !!(opts.header === true || opts.eyebrow || opts.title || opts.titleHtml);
    var section = el('section', {
      id: opts.id || undefined,
      className: 'ump-scene' + (opts.active ? ' is-active' : '') + (hasHeader ? '' : ' ump-no-header'),
    });

    var header = null;
    var titleEl = null;
    if (hasHeader) {
      header = el('div', { className: 'ump-zone-header' });
      if (opts.eyebrow) {
        header.appendChild(el('div', { className: 'ump-eyebrow', text: opts.eyebrow }));
      }
      titleEl = el('h1', { className: 'ump-title' });
      if (opts.titleHtml) titleEl.innerHTML = opts.titleHtml;
      else titleEl.textContent = opts.title || '';
      header.appendChild(titleEl);
      section.appendChild(header);
    }

    var stage = el('div', { className: 'ump-zone-stage', 'data-layout': layout });
    var slotA = el('div', { className: 'ump-slot-a' });
    if (opts.frameless) {
      slotA.classList.add('ump-stage-frameless');
    } else if (opts.slotAFrame !== false) {
      slotA.classList.add('ump-stage-frame');
    }
    if (opts.slotA) {
      if (typeof opts.slotA === 'string') slotA.innerHTML = opts.slotA;
      else slotA.appendChild(opts.slotA);
    }
    stage.appendChild(slotA);

    var slotB = el('div', { className: 'ump-slot-b' });
    if (opts.slotB) {
      if (typeof opts.slotB === 'string') slotB.innerHTML = opts.slotB;
      else slotB.appendChild(opts.slotB);
    }
    stage.appendChild(slotB);

    if (opts.footnote) {
      stage.appendChild(el('div', { className: 'ump-footnote', text: opts.footnote }));
    }

    section.appendChild(stage);

    var parent = opts.parent || document.querySelector('.ump-canvas');
    if (parent) parent.appendChild(section);

    return {
      root: section,
      header: header,
      eyebrow: header ? header.querySelector('.ump-eyebrow') : null,
      title: titleEl,
      stage: stage,
      slotA: slotA,
      slotB: slotB,
    };
  }

  /* ===== Icons (26 Crisp Geometric Primitives) ===== */

  var ICON_PATHS = {
    sun: '<circle cx="12" cy="12" r="4.5" fill="currentColor"/><g stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="12" y1="2" x2="12" y2="4.5"/><line x1="12" y1="19.5" x2="12" y2="22"/><line x1="2" y1="12" x2="4.5" y2="12"/><line x1="19.5" y1="12" x2="22" y2="12"/><line x1="4.9" y1="4.9" x2="6.7" y2="6.7"/><line x1="17.3" y1="17.3" x2="19.1" y2="19.1"/><line x1="19.1" y1="4.9" x2="17.3" y2="6.7"/><line x1="6.7" y1="17.3" x2="4.9" y2="19.1"/></g>',
    snowflake: '<g stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="12" y1="2" x2="12" y2="22"/><line x1="3.3" y1="7" x2="20.7" y2="17"/><line x1="20.7" y1="7" x2="3.3" y2="17"/><path d="M9.5 4.5L12 7l2.5-2.5M9.5 19.5L12 17l2.5 2.5M4.5 9.8L7.5 10.5 6.8 13.5M19.5 14.2L16.5 13.5 17.2 10.5" fill="none"/></g>',
    rain: '<path d="M7 14h9.5a3.5 3.5 0 0 0 .5-7 5 5 0 0 0-9.6-1.2A3.8 3.8 0 0 0 7 14z" fill="currentColor" opacity=".88"/><g stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="8" y1="17" x2="6.8" y2="21"/><line x1="12.5" y1="17" x2="11.3" y2="21"/><line x1="17" y1="17" x2="15.8" y2="21"/></g>',
    cloud: '<path d="M6.5 18h11a4 4 0 0 0 .6-7.9 5.5 5.5 0 0 0-10.6-1.4A4.2 4.2 0 0 0 6.5 18z" fill="currentColor"/>',
    wind: '<g fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M3 8h11a2.5 2.5 0 1 0-2.5-2.5"/><path d="M3 12h15a2.5 2.5 0 1 1-2.5 2.5"/><path d="M3 16h8a2 2 0 1 1-2 2"/></g>',
    thermometer: '<path d="M10 4a2 2 0 1 1 4 0v9.2a4 4 0 1 1-4 0V4z" fill="none" stroke="currentColor" stroke-width="2.2"/><circle cx="12" cy="16.5" r="2.2" fill="currentColor"/><line x1="12" y1="8" x2="12" y2="16" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
    compass: '<circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" stroke-width="2"/><polygon points="15.5,8.5 13.4,13.4 8.5,15.5 10.6,10.6" fill="currentColor"/>',
    globe: '<circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" stroke-width="2"/><ellipse cx="12" cy="12" rx="4.2" ry="9.5" fill="none" stroke="currentColor" stroke-width="1.8"/><line x1="2.8" y1="9" x2="21.2" y2="9" stroke="currentColor" stroke-width="1.8"/><line x1="2.8" y1="15" x2="21.2" y2="15" stroke="currentColor" stroke-width="1.8"/>',
    clock: '<circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" stroke-width="2.2"/><polyline points="12,6.5 12,12 16,14.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    flame: '<path d="M12 2.5c2.8 3.2 5.5 6.4 5.5 10a5.5 5.5 0 1 1-11 0c0-2.1 1-4.2 2.5-5.8.3 1.7 1.3 2.5 2.2 2.5-.6-2.3.1-4.7.8-6.7z" fill="currentColor"/>',
    droplet: '<path d="M12 2.5C8.5 7.5 6 10.8 6 14.5a6 6 0 0 0 12 0c0-3.7-2.5-7-6-12z" fill="currentColor"/>',
    leaf: '<path d="M20 4C11 4 5 9.5 5 17c0 .8.1 1.5.2 2.2 6.8-.4 12.8-5.3 14.8-15.2z" fill="currentColor"/><path d="M4 20c3.5-4 7.5-7.5 12-10" fill="none" stroke="rgba(255,255,255,0.55)" stroke-width="1.8" stroke-linecap="round"/>',
    bolt: '<polygon points="13,2 4.5,13.5 11.5,13.5 10.5,22 19.5,10.5 12.5,10.5" fill="currentColor"/>',
    train: '<rect x="5" y="3" width="14" height="15" rx="3" fill="none" stroke="currentColor" stroke-width="2"/><line x1="5" y1="11" x2="19" y2="11" stroke="currentColor" stroke-width="2"/><circle cx="8.5" cy="14.5" r="1.2" fill="currentColor"/><circle cx="15.5" cy="14.5" r="1.2" fill="currentColor"/><line x1="8" y1="18" x2="6" y2="21.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><line x1="16" y1="18" x2="18" y2="21.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    building: '<rect x="4" y="3" width="16" height="18" rx="1.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8.5 7h2M13.5 7h2M8.5 11h2M13.5 11h2M8.5 15h2M13.5 15h2" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    chart: '<rect x="3" y="13" width="4" height="8" rx="1" fill="currentColor"/><rect x="10" y="8" width="4" height="13" rx="1" fill="currentColor"/><rect x="17" y="3" width="4" height="18" rx="1" fill="currentColor"/>',
    check: '<circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" stroke-width="2"/><polyline points="8,12.5 10.8,15.3 16.5,9" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>',
    warning: '<polygon points="12,3 21.5,19.5 2.5,19.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><line x1="12" y1="9" x2="12" y2="14" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="17" r="1.2" fill="currentColor"/>',
    question: '<circle cx="12" cy="12" r="9.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M9.3 9.2a2.8 2.8 0 0 1 5.4 1c0 1.8-2.7 2.2-2.7 4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="17.2" r="1.2" fill="currentColor"/>',
    crown: '<polygon points="3,18 5,8 9.5,12.5 12,6 14.5,12.5 19,8 21,18" fill="currentColor"/><rect x="3" y="19" width="18" height="2.2" rx="1" fill="currentColor"/>',
    'arrow-up': '<line x1="12" y1="20" x2="12" y2="5" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/><polyline points="6.5,10.5 12,4.5 17.5,10.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
    'arrow-down': '<line x1="12" y1="4" x2="12" y2="19" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/><polyline points="6.5,13.5 12,19.5 17.5,13.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
    calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><line x1="3.5" y1="10" x2="20.5" y2="10" stroke="currentColor" stroke-width="2"/><line x1="8" y1="2.5" x2="8" y2="6.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><line x1="16" y1="2.5" x2="16" y2="6.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    users: '<circle cx="9" cy="8.5" r="3" fill="currentColor"/><path d="M3.5 19c.5-3.2 2.8-5 5.5-5s5 1.8 5.5 5" fill="currentColor"/><circle cx="16.5" cy="9.5" r="2.3" fill="currentColor" opacity=".75"/><path d="M15.5 14.5c2.3.4 4.2 1.9 4.8 4.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
    shield: '<path d="M12 2.5L4.5 5.5v6c0 5.1 3.2 8.7 7.5 10 4.3-1.3 7.5-4.9 7.5-10v-6L12 2.5z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/>',
    spark: '<polygon points="12,2 14.3,9.7 22,12 14.3,14.3 12,22 9.7,14.3 2,12 9.7,9.7" fill="currentColor"/>',
  };

  function icon(name, opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var size = opts.size || 48;
    var color = toneColor(theme, opts.tone || opts.color || 'accent');
    var markup = ICON_PATHS[name] || ICON_PATHS.spark;
    var svg = svgEl('svg', {
      width: size,
      height: size,
      viewBox: '0 0 24 24',
      'aria-hidden': 'true',
      style: 'display:block;flex:0 0 auto;color:' + color + ';',
    });
    svg.innerHTML = markup;
    return svg;
  }

  /* ===== Cards, Badges, Steppers, Callouts ===== */

  function badge(text, opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var color = toneColor(theme, opts.tone || 'accent');
    var node = el('div', {
      className: 'ump-badge',
      style: {
        borderColor: color,
        color: opts.filled ? (theme.isDark ? '#0B0E14' : '#FFFFFF') : color,
        background: opts.filled ? color : undefined,
      },
    });
    if (opts.icon) {
      node.appendChild(icon(opts.icon, {
        size: 26,
        color: opts.filled ? (theme.isDark ? '#0B0E14' : '#FFFFFF') : color,
        theme: theme,
      }));
    }
    node.appendChild(el('span', { text: text }));
    return node;
  }

  function statCard(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var color = toneColor(theme, opts.tone || 'accent');
    var card = el('div', {
      className: 'ump-card',
      style: { borderColor: opts.highlight ? color : undefined },
    });
    var header = el('div', { className: 'ump-card-header' });
    if (opts.icon) {
      header.appendChild(icon(opts.icon, { size: 36, color: color, theme: theme }));
    }
    header.appendChild(el('div', { className: 'ump-card-kicker', text: opts.kicker || '', style: { color: color } }));
    card.appendChild(header);
    card.appendChild(el('div', { className: 'ump-card-value', text: opts.value || '' }));
    if (opts.sub) {
      card.appendChild(el('div', { className: 'ump-card-sub', text: opts.sub }));
    }
    if (typeof opts.progress === 'number') {
      card.appendChild(el('div', { className: 'ump-stat-bar' }, [
        el('div', {
          className: 'ump-stat-bar-fill',
          style: { width: clamp(opts.progress, 0, 1) * 100 + '%', background: color },
        }),
      ]));
    }
    return card;
  }

  function compareCards(left, right, opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var grid = el('div', { className: 'ump-card-grid' });
    [left, right].forEach(function (item) {
      if (!item) return;
      var color = toneColor(theme, item.tone || 'accent');
      var card = el('div', {
        className: 'ump-card',
        style: { borderColor: color },
      });
      var hdr = el('div', { className: 'ump-card-header' });
      if (item.icon) hdr.appendChild(icon(item.icon, { size: 42, color: color, theme: theme }));
      if (item.kicker) hdr.appendChild(el('div', { className: 'ump-card-kicker', text: item.kicker, style: { color: color } }));
      card.appendChild(hdr);
      card.appendChild(el('div', { className: 'ump-card-value', text: item.title || '', style: { color: color } }));
      if (item.sub) card.appendChild(el('div', { className: 'ump-card-sub', text: item.sub }));
      grid.appendChild(card);
    });
    return grid;
  }

  function stepper(items, activeIndex, opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var wrap = el('div', { className: 'ump-stepper' });
    (items || []).forEach(function (item, idx) {
      var isAct = idx === activeIndex;
      var label = typeof item === 'string' ? item : item.label;
      var stepTag = typeof item === 'string' ? ('0' + (idx + 1)).slice(-2) : (item.num || ('0' + (idx + 1)).slice(-2));
      var node = el('div', {
        className: 'ump-step' + (isAct ? ' is-active' : ''),
        style: isAct ? { borderColor: theme.accent } : undefined,
      }, [
        el('div', { className: 'ump-step-num', text: stepTag }),
        el('div', { className: 'ump-step-label', text: label }),
      ]);
      wrap.appendChild(node);
    });
    return wrap;
  }

  function calloutPin(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var color = toneColor(theme, opts.tone || 'accent');
    var x = opts.x || 0;
    var y = opts.y || 0;
    var dx = opts.dx === undefined ? 120 : opts.dx;
    var dy = opts.dy === undefined ? -70 : opts.dy;
    var bx = x + dx;
    var by = y + dy;
    var bw = opts.width || 240;
    var bh = opts.height || (opts.sub ? 66 : 46);
    var align = opts.align || (dx === 0 && dy === 0 ? 'center' : (dx < 0 ? 'right' : 'left'));
    var rectX = align === 'center' ? bx - bw / 2 : (align === 'right' ? bx - bw : bx);
    var rectY = by - bh / 2;

    var g = svgEl('g', {
      'class': 'ump-callout',
      'data-callout': opts.id || opts.label || '',
    });
    if (dx !== 0 || dy !== 0) {
      g.appendChild(svgEl('polyline', {
        points: fx(x) + ',' + fx(y) + ' ' + fx(x + dx * 0.45) + ',' + fx(by) + ' ' + fx(bx) + ',' + fx(by),
        fill: 'none',
        stroke: color,
        'stroke-width': 3.5,
        'stroke-linecap': 'round',
        'stroke-linejoin': 'round',
      }));
      g.appendChild(svgEl('circle', { cx: x, cy: y, r: 7, fill: color, stroke: theme.ground, 'stroke-width': 3 }));
    }
    g.appendChild(svgEl('rect', {
      x: rectX, y: rectY, width: bw, height: bh, rx: Math.min(theme.radius, 14),
      fill: theme.isDark ? 'rgba(11,16,28,0.92)' : '#FFFFFF',
      stroke: color, 'stroke-width': 3,
    }));
    g.appendChild(svgEl('text', {
      x: rectX + bw / 2, y: rectY + (opts.sub ? 27 : 30),
      'text-anchor': 'middle', 'font-family': theme.fontMono, 'font-weight': 800,
      'font-size': opts.fontSize || 18, fill: color, text: opts.label || '',
    }));
    if (opts.sub) {
      g.appendChild(svgEl('text', {
        x: rectX + bw / 2, y: rectY + 51,
        'text-anchor': 'middle', 'font-family': theme.fontBody, 'font-weight': 700,
        'font-size': 16, fill: theme.ink, text: opts.sub,
      }));
    }
    return g;
  }

  /* ===== Curved Arrows with True Geometric Polygon Arrowheads ===== */

  function quadPoint(p0, p1, p2, t) {
    var u = 1 - t;
    return [
      u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
      u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1],
    ];
  }

  function quadTangent(p0, p1, p2, t) {
    var u = 1 - t;
    return [
      2 * u * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0]),
      2 * u * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1]),
    ];
  }

  function arrowheadPolygon(tip, angleRad, size, color) {
    var cos = Math.cos(angleRad);
    var sin = Math.sin(angleRad);
    var back = size * 1.15;
    var wing = size * 0.68;
    var pTip = [tip[0] + cos * (size * 0.35), tip[1] + sin * (size * 0.35)];
    var pLeft = [pTip[0] - cos * back - sin * wing, pTip[1] - sin * back + cos * wing];
    var pNotch = [pTip[0] - cos * (back * 0.72), pTip[1] - sin * (back * 0.72)];
    var pRight = [pTip[0] - cos * back + sin * wing, pTip[1] - sin * back - cos * wing];
    return svgEl('polygon', {
      points: [pTip, pLeft, pNotch, pRight].map(function (pt) {
        return fx(pt[0]) + ',' + fx(pt[1]);
      }).join(' '),
      fill: color,
    });
  }

  function curvedArrow(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var p0 = opts.from || [100, 100];
    var p2 = opts.to || [300, 260];
    var mx = (p0[0] + p2[0]) / 2;
    var my = (p0[1] + p2[1]) / 2;
    var dx = p2[0] - p0[0];
    var dy = p2[1] - p0[1];
    var len = Math.hypot(dx, dy) || 1;
    var bend = opts.bend === undefined ? 70 : opts.bend;
    var p1 = opts.control || [mx - (dy / len) * bend, my + (dx / len) * bend];
    var prog = opts.progress === undefined ? 1 : clamp(opts.progress, 0.01, 1);
    var color = toneColor(theme, opts.color || opts.tone || 'accent');
    var width = opts.width || 10;
    var headSize = opts.headSize || Math.max(20, width * 2.1);

    var g = svgEl('g', { id: opts.id || undefined, className: 'ump-curved-arrow' });
    var steps = 28;
    var pts = [];
    for (var i = 0; i <= steps; i++) {
      var t = (i / steps) * prog;
      pts.push(quadPoint(p0, p1, p2, t));
    }
    var tip = pts[pts.length - 1];
    var tan = quadTangent(p0, p1, p2, prog);
    var angle = Math.atan2(tan[1], tan[0]);

    var pathAttr = {
      points: pts.map(function (pt) { return fx(pt[0]) + ',' + fx(pt[1]); }).join(' '),
      fill: 'none',
      stroke: color,
      'stroke-width': width,
      'stroke-linecap': 'round',
      'stroke-linejoin': 'round',
      opacity: opts.opacity === undefined ? 0.95 : opts.opacity,
    };
    if (opts.dashed) {
      pathAttr['stroke-dasharray'] = typeof opts.dashed === 'string' ? opts.dashed : (width * 1.4 + ' ' + width * 1.2);
    }
    g.appendChild(svgEl('polyline', pathAttr));
    if (prog > 0.05) {
      g.appendChild(arrowheadPolygon(tip, angle, headSize, color));
    }
    if (opts.label && prog > 0.55) {
      var mid = quadPoint(p0, p1, p2, 0.5);
      var lx = mid[0] + (opts.labelDx || 0);
      var ly = mid[1] + (opts.labelDy || -18);
      g.appendChild(svgEl('text', {
        x: fx(lx), y: fx(ly), 'text-anchor': 'middle',
        'font-family': theme.fontMono, 'font-weight': 800, 'font-size': 20,
        fill: color, text: opts.label,
      }));
    }
    return g;
  }

  function flowBand(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var streams = opts.streams || [];
    var color = toneColor(theme, opts.color || opts.tone || 'cold');
    var prog = opts.progress === undefined ? 1 : clamp(opts.progress, 0, 1);
    var phase = opts.phase || 0;
    var g = svgEl('g', { className: 'ump-flow-band' });
    streams.forEach(function (st, idx) {
      var streamProg = clamp((prog - idx * 0.08) / Math.max(0.3, 1 - streams.length * 0.08), 0, 1);
      if (streamProg <= 0.02) return;
      g.appendChild(curvedArrow({
        from: st.from,
        to: st.to,
        control: st.control,
        bend: st.bend,
        color: color,
        width: st.width || opts.width || 11,
        headSize: st.headSize || opts.headSize || 24,
        progress: streamProg,
        opacity: st.opacity === undefined ? 0.9 : st.opacity,
        theme: theme,
      }));
      if (opts.dots) {
        for (var d = 0; d < 3; d++) {
          var dt = ((phase + idx * 0.23 + d * 0.33) % 1) * streamProg;
          var p0 = st.from, p2 = st.to;
          var p1 = st.control || [(p0[0] + p2[0]) / 2, (p0[1] + p2[1]) / 2];
          var pt = quadPoint(p0, p1, p2, dt);
          g.appendChild(svgEl('circle', {
            cx: fx(pt[0]), cy: fx(pt[1]), r: 6,
            fill: opts.dotColor || theme.ink, opacity: 0.78,
          }));
        }
      }
    });
    return g;
  }

  /* ===== Data Visualization Primitives ===== */

  function barChart(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var items = opts.items || [];
    var w = opts.width || 880;
    var h = opts.height || 300;
    var prog = opts.progress === undefined ? 1 : clamp(opts.progress, 0, 1);
    var svg = svgEl('svg', { viewBox: '0 0 ' + w + ' ' + h, width: '100%', height: '100%' });
    var maxVal = Math.max.apply(null, items.map(function (it) { return it.value || 0; }).concat([1]));
    var count = items.length || 1;
    var padX = 56, padTop = 36, padBottom = 56;
    var plotW = w - padX * 2;
    var plotH = h - padTop - padBottom;
    var step = plotW / count;
    var barW = Math.min(110, step * 0.56);

    svg.appendChild(svgEl('line', {
      x1: padX, y1: padTop + plotH, x2: w - padX, y2: padTop + plotH,
      stroke: theme.border, 'stroke-width': 2.5,
    }));

    items.forEach(function (it, idx) {
      var p = easeOutCubic(stagger(prog, idx, 0.1, 0.65));
      var bh = (it.value / maxVal) * plotH * p;
      var cx = padX + step * (idx + 0.5);
      var bx = cx - barW / 2;
      var by = padTop + plotH - bh;
      var col = toneColor(theme, it.tone || it.color || 'accent');
      svg.appendChild(svgEl('rect', {
        x: fx(bx), y: fx(by), width: fx(barW), height: fx(Math.max(0, bh)),
        rx: Math.min(theme.radius, 12), fill: col,
      }));
      svg.appendChild(svgEl('text', {
        x: fx(cx), y: fx(by - 12), 'text-anchor': 'middle',
        'font-family': theme.fontMono, 'font-weight': 800, 'font-size': 22,
        fill: theme.ink, text: it.display || String(Math.round(it.value * p)),
      }));
      svg.appendChild(svgEl('text', {
        x: fx(cx), y: fx(padTop + plotH + 34), 'text-anchor': 'middle',
        'font-family': theme.fontBody, 'font-weight': 700, 'font-size': 22,
        fill: theme.muted, text: it.label || '',
      }));
    });
    return svg;
  }

  function donutChart(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var segments = opts.segments || [];
    var size = opts.size || 320;
    var r = size * 0.36;
    var strokeW = opts.thickness || 34;
    var circ = 2 * Math.PI * r;
    var prog = opts.progress === undefined ? 1 : clamp(opts.progress, 0, 1);
    var total = segments.reduce(function (acc, s) { return acc + (s.value || 0); }, 0) || 1;
    var svg = svgEl('svg', { viewBox: '0 0 ' + size + ' ' + size, width: size, height: size });
    var cx = size / 2, cy = size / 2;

    svg.appendChild(svgEl('circle', {
      cx: cx, cy: cy, r: r, fill: 'none', stroke: theme.surface2, 'stroke-width': strokeW,
    }));

    var offset = 0;
    segments.forEach(function (seg) {
      var frac = (seg.value || 0) / total;
      var segLen = circ * frac * prog;
      var col = toneColor(theme, seg.tone || seg.color || 'accent');
      svg.appendChild(svgEl('circle', {
        cx: cx, cy: cy, r: r, fill: 'none', stroke: col, 'stroke-width': strokeW,
        'stroke-dasharray': fx(segLen) + ' ' + fx(circ),
        'stroke-dashoffset': fx(-offset),
        transform: 'rotate(-90 ' + cx + ' ' + cy + ')',
        'stroke-linecap': theme.radius === 0 ? 'butt' : 'round',
      }));
      offset += circ * frac * prog;
    });

    if (opts.centerValue) {
      svg.appendChild(svgEl('text', {
        x: cx, y: cy + 8, 'text-anchor': 'middle',
        'font-family': theme.fontDisplay, 'font-weight': 900, 'font-size': 44,
        fill: theme.ink, text: opts.centerValue,
      }));
    }
    if (opts.centerLabel) {
      svg.appendChild(svgEl('text', {
        x: cx, y: cy + 38, 'text-anchor': 'middle',
        'font-family': theme.fontMono, 'font-weight': 700, 'font-size': 18,
        fill: theme.muted, text: opts.centerLabel,
      }));
    }
    return svg;
  }

  function thermometer(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var level = clamp(opts.level === undefined ? 0.65 : opts.level, 0, 1);
    var color = toneColor(theme, opts.tone || 'warm');
    var svg = svgEl('svg', { viewBox: '0 0 160 320', width: opts.width || 130, height: opts.height || 260 });
    svg.appendChild(svgEl('rect', {
      x: 52, y: 20, width: 46, height: 210, rx: 23,
      fill: theme.surface2, stroke: theme.border, 'stroke-width': 4,
    }));
    var fillH = 160 * level;
    svg.appendChild(svgEl('rect', {
      x: 61, y: 215 - fillH, width: 28, height: fillH + 20, rx: 14, fill: color,
    }));
    svg.appendChild(svgEl('circle', {
      cx: 75, cy: 256, r: 40, fill: theme.surface2, stroke: theme.border, 'stroke-width': 4,
    }));
    svg.appendChild(svgEl('circle', { cx: 75, cy: 256, r: 29, fill: color }));
    if (opts.highLabel) {
      svg.appendChild(svgEl('text', {
        x: 110, y: 56, 'font-family': theme.fontMono, 'font-weight': 800, 'font-size': 22,
        fill: theme.ink, text: opts.highLabel,
      }));
    }
    if (opts.lowLabel) {
      svg.appendChild(svgEl('text', {
        x: 110, y: 190, 'font-family': theme.fontMono, 'font-weight': 800, 'font-size': 22,
        fill: theme.muted, text: opts.lowLabel,
      }));
    }
    return svg;
  }

  /* ===== Stylized Geographic & Science Primitives ===== */

  // Detailed stylized island paths in a normalized 640x240 frame (origin 0,0)
  var INDONESIA_ISLANDS = [
    { id: 'sumatra', d: 'M14 26 L36 14 L58 28 L86 58 L118 88 L142 122 L158 148 L144 166 L122 152 L96 122 L64 88 L36 58 Z' },
    { id: 'jawa', d: 'M158 170 L196 170 L236 176 L278 182 L302 192 L292 200 L246 198 L194 192 L154 184 Z' },
    { id: 'kalimantan', d: 'M216 58 L252 38 L286 24 L314 30 L322 50 L312 68 L334 86 L326 112 L306 136 L276 138 L254 146 L232 138 L216 120 L226 98 L212 76 Z' },
    { id: 'sulawesi', d: 'M356 64 L416 54 L424 72 L382 82 L386 106 L418 118 L402 134 L376 122 L384 156 L366 164 L358 132 L344 158 L330 148 L344 108 Z' },
    { id: 'nusa-tenggara', d: 'M312 188 L358 186 L402 190 L446 192 L442 206 L392 204 L344 200 L310 198 Z' },
    { id: 'maluku', d: 'M434 72 L462 78 L458 104 L434 98 Z M448 122 L480 124 L476 142 L444 138 Z' },
    { id: 'papua', d: 'M494 98 L534 88 L544 114 L574 110 L626 128 L628 176 L584 168 L546 148 L512 142 L496 120 Z' },
  ];

  function mapIndonesia(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var land = toneColor(theme, opts.landTone || 'land');
    var stroke = opts.stroke || theme.ground;
    var fullFrame = !!opts.showOcean && !opts.frameless;
    var preserve = opts.fit === 'cover' ? 'xMidYMid slice' : 'xMidYMid meet';
    var vbW = 640;
    var vbH = fullFrame ? 420 : 240;
    var yShift = fullFrame ? 90 : 0;
    var svg = svgEl('svg', {
      viewBox: '0 0 ' + vbW + ' ' + vbH,
      width: opts.width || '100%',
      height: opts.height || '100%',
      preserveAspectRatio: preserve,
      'aria-label': 'Peta Kepulauan Indonesia',
    });
    if (fullFrame) {
      svg.appendChild(svgEl('rect', { width: vbW, height: vbH, fill: theme.semantic.water }));
      var grid = svgEl('g', { stroke: theme.ink, 'stroke-width': 1, opacity: 0.08 });
      [128, 256, 384, 512].forEach(function (gx) {
        grid.appendChild(svgEl('line', { x1: gx, y1: 0, x2: gx, y2: vbH }));
      });
      [105, 210, 315].forEach(function (gy) {
        grid.appendChild(svgEl('line', { x1: 0, y1: gy, x2: vbW, y2: gy }));
      });
      svg.appendChild(grid);
    }
    if (opts.equator !== false) {
      svg.appendChild(svgEl('line', {
        x1: 8, y1: 108 + yShift, x2: 632, y2: 108 + yShift,
        stroke: theme.semantic.landHighlight, 'stroke-width': 2.5, 'stroke-dasharray': '10 8', opacity: 0.78,
      }));
      if (fullFrame) {
        svg.appendChild(svgEl('text', {
          x: 24, y: 42, 'font-family': theme.fontMono, 'font-weight': 800, 'font-size': 18,
          'letter-spacing': '0.08em', fill: theme.accent, text: 'NUSANTARA • 0° KHATULISTIWA',
        }));
      }
    }
    var group = svgEl('g', {
      className: 'ump-indonesia-islands',
      transform: yShift ? ('translate(0,' + yShift + ')') : undefined,
    });
    var prog = opts.progress === undefined ? 1 : clamp(opts.progress, 0, 1);
    INDONESIA_ISLANDS.forEach(function (isl, idx) {
      var p = easeOutBack(stagger(prog, idx, 0.06, 0.45), 1.3);
      var col = (opts.highlight === isl.id) ? theme.semantic.landHighlight : land;
      group.appendChild(svgEl('path', {
        'data-island': isl.id,
        d: isl.d,
        fill: col,
        stroke: stroke,
        'stroke-width': 3.5,
        'stroke-linejoin': 'round',
        opacity: p,
      }));
    });
    svg.appendChild(group);
    return svg;
  }

  function mapAsiaAustralia(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var monsoon = opts.monsoon || 'none'; // 'none' | 'overview' | 'wet-west' | 'dry-east'
    var windProg = opts.windProgress === undefined ? 1 : clamp(opts.windProgress, 0, 1);
    var phase = opts.phase || 0;
    var preserve = opts.fit === 'cover' ? 'xMidYMid slice' : 'xMidYMid meet';

    var svg = svgEl('svg', {
      viewBox: '0 0 900 620',
      width: '100%',
      height: '100%',
      preserveAspectRatio: preserve,
      'aria-label': 'Peta Asia, Indonesia, dan Australia',
    });

    // Ocean frame
    if (!opts.frameless) {
      svg.appendChild(svgEl('rect', {
        x: 0, y: 0, width: 900, height: 620,
        fill: theme.semantic.water,
      }));
    }

    // Subtle longitude/latitude grid
    var grid = svgEl('g', { stroke: theme.ink, 'stroke-width': 1, opacity: 0.08 });
    [150, 300, 450, 600, 750].forEach(function (gx) {
      grid.appendChild(svgEl('line', { x1: gx, y1: 0, x2: gx, y2: 620 }));
    });
    [155, 310, 465].forEach(function (gy) {
      grid.appendChild(svgEl('line', { x1: 0, y1: gy, x2: 900, y2: gy }));
    });
    svg.appendChild(grid);

    // Equator 0 deg
    svg.appendChild(svgEl('line', {
      x1: 24, y1: 312, x2: 876, y2: 312,
      stroke: theme.semantic.landHighlight, 'stroke-width': 2.5, 'stroke-dasharray': '12 10', opacity: 0.65,
    }));

    // Asia Mainland (top, sloping into Pacific ocean east of x=730)
    var asiaColor = monsoon === 'wet-west' ? theme.semantic.cold : theme.semantic.land;
    var asia = svgEl('g', { 'data-region': 'asia' });
    asia.appendChild(svgEl('path', {
      d: 'M-10 -10 L772 -10 L758 64 L728 118 L692 126 L656 178 L602 198 L546 184 L506 206 L466 196 L422 224 L376 254 L344 240 L330 198 L286 154 L232 194 L182 148 L128 176 L62 152 L-10 170 Z',
      fill: asiaColor,
      stroke: theme.ground,
      'stroke-width': 4,
      'stroke-linejoin': 'round',
      opacity: monsoon === 'wet-west' ? 0.92 : 0.85,
    }));
    // Japan / Taiwan islands cleanly in the Pacific ocean east of Asia mainland
    asia.appendChild(svgEl('path', {
      d: 'M804 54 L842 36 L856 58 L838 92 L808 112 L794 94 Z M746 138 L764 130 L762 158 L744 154 Z',
      fill: asiaColor, stroke: theme.ground, 'stroke-width': 3, 'stroke-linejoin': 'round',
    }));
    asia.appendChild(svgEl('text', {
      'data-region-label': 'asia',
      x: 450, y: 68, 'text-anchor': 'middle', 'font-family': theme.fontDisplay,
      'font-weight': 900, 'font-size': 40, 'letter-spacing': '0.06em',
      fill: theme.isDark ? '#FFFFFF' : theme.ground, text: 'BENUA ASIA',
    }));
    svg.appendChild(asia);

    // Australia + Tasmania (bottom)
    var ausColor = monsoon === 'dry-east' ? theme.semantic.warm : (monsoon === 'wet-west' ? '#C47E47' : theme.semantic.warm);
    var aus = svgEl('g', { 'data-region': 'australia' });
    aus.appendChild(svgEl('path', {
      d: 'M348 456 L418 422 L470 434 L502 414 L548 424 L592 448 L636 410 L666 456 L724 494 L732 544 L692 574 L636 570 L584 548 L516 544 L444 554 L366 564 L334 524 Z',
      fill: ausColor,
      stroke: theme.ground,
      'stroke-width': 4,
      'stroke-linejoin': 'round',
    }));
    aus.appendChild(svgEl('path', {
      d: 'M658 584 L682 584 L676 604 L656 600 Z',
      fill: ausColor, stroke: theme.ground, 'stroke-width': 3,
    }));
    aus.appendChild(svgEl('text', {
      'data-region-label': 'australia',
      x: 536, y: monsoon === 'dry-east' ? 540 : 514, 'text-anchor': 'middle', 'font-family': theme.fontDisplay,
      'font-weight': 900, 'font-size': 34, 'letter-spacing': '0.04em',
      fill: '#FFFFFF', text: 'AUSTRALIA',
    }));
    svg.appendChild(aus);

    // Indonesia Archipelago (center)
    var indoWrap = svgEl('g', {
      'data-region': 'indonesia',
      transform: 'translate(230, 236) scale(0.74)',
    });
    INDONESIA_ISLANDS.forEach(function (isl) {
      indoWrap.appendChild(svgEl('path', {
        'data-island': isl.id,
        d: isl.d,
        fill: theme.semantic.landHighlight,
        stroke: theme.ground,
        'stroke-width': 4.5,
        'stroke-linejoin': 'round',
      }));
    });
    svg.appendChild(indoWrap);

    svg.appendChild(svgEl('text', {
      'data-region-label': 'equator',
      x: 24, y: 298, 'text-anchor': 'start', 'font-family': theme.fontMono,
      'font-weight': 800, 'font-size': 18, fill: theme.semantic.landHighlight,
      text: '0° KHATULISTIWA',
    }));

    // Monsoon flow overlays (semantically locked cold vs warm + geometric arrowheads)
    if (monsoon === 'overview') {
      svg.appendChild(curvedArrow({
        from: [660, 170], to: [560, 286], bend: -75,
        color: theme.semantic.cold, width: 12, headSize: 28, progress: windProg,
        label: 'OKT–MAR', labelDx: 68, labelDy: -8, theme: theme,
      }));
      svg.appendChild(curvedArrow({
        from: [660, 460], to: [560, 344], bend: 75,
        color: theme.semantic.warm, width: 12, headSize: 28, progress: windProg,
        label: 'APR–SEP', labelDx: 68, labelDy: 24, theme: theme,
      }));
    } else if (monsoon === 'wet-west') {
      svg.appendChild(flowBand({
        color: theme.semantic.cold,
        width: 12,
        headSize: 28,
        progress: windProg,
        phase: phase,
        dots: true,
        dotColor: '#FFFFFF',
        theme: theme,
        streams: [
          { from: [334, 184], control: [322, 262], to: [364, 342] },
          { from: [452, 196], control: [462, 268], to: [484, 346] },
          { from: [594, 190], control: [604, 264], to: [618, 340] },
        ],
      }));
      // Rain streaks over Nusantara once wind reaches center
      if (windProg > 0.55) {
        var rainAlpha = invLerp(0.55, 0.9, windProg);
        var rainG = svgEl('g', { opacity: fx(rainAlpha) });
        for (var r = 0; r < 12; r++) {
          var rx = 310 + r * 32;
          var ry = 350 + ((r * 29 + phase * 42) % 36);
          rainG.appendChild(svgEl('line', {
            x1: fx(rx), y1: fx(ry), x2: fx(rx - 8), y2: fx(ry + 22),
            stroke: theme.semantic.cold, 'stroke-width': 4.5, 'stroke-linecap': 'round',
          }));
        }
        svg.appendChild(rainG);
      }
      svg.appendChild(calloutPin({
        id: 'wet-high-pressure',
        x: 162, y: 118, dx: 0, dy: 0, width: 288, height: 60,
        label: 'TEKANAN TINGGI (DINGIN)', sub: 'Angin bawa uap air laut',
        tone: 'cold', theme: theme,
      }));
      svg.appendChild(calloutPin({
        id: 'wet-season',
        x: 758, y: 210, dx: 0, dy: 0, width: 256, height: 60,
        label: 'MUSIM HUJAN', sub: 'Oktober – Maret',
        tone: 'cold', theme: theme,
      }));
      svg.appendChild(calloutPin({
        id: 'wet-low-pressure',
        x: 162, y: 540, dx: 0, dy: 0, width: 272, height: 60,
        label: 'TEKANAN RENDAH', sub: 'Menarik angin ke selatan',
        tone: 'warm', theme: theme,
      }));
    } else if (monsoon === 'dry-east') {
      svg.appendChild(flowBand({
        color: theme.semantic.warm,
        width: 12,
        headSize: 28,
        progress: windProg,
        phase: phase,
        dots: true,
        dotColor: theme.semantic.sun,
        theme: theme,
        streams: [
          { from: [435, 500], control: [386, 405], to: [342, 316] },
          { from: [536, 486], control: [498, 396], to: [462, 306] },
          { from: [632, 496], control: [612, 400], to: [588, 308] },
        ],
      }));
      svg.appendChild(calloutPin({
        id: 'dry-high-pressure',
        x: 162, y: 540, dx: 0, dy: 0, width: 288, height: 60,
        label: 'GURUN KERING & PANAS', sub: 'Tekanan tinggi Australia',
        tone: 'warm', theme: theme,
      }));
      svg.appendChild(calloutPin({
        id: 'dry-season',
        x: 752, y: 210, dx: 0, dy: 0, width: 256, height: 60,
        label: 'MUSIM KEMARAU', sub: 'April – September',
        tone: 'warm', theme: theme,
      }));
    }

    return svg;
  }

  function mapWorld(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var preserve = opts.fit === 'cover' ? 'xMidYMid slice' : 'xMidYMid meet';
    var svg = svgEl('svg', { viewBox: '0 0 900 480', width: '100%', height: '100%', preserveAspectRatio: preserve, 'aria-label': 'Peta Dunia' });
    if (!opts.frameless) {
      svg.appendChild(svgEl('rect', { width: 900, height: 480, fill: theme.semantic.water }));
    }
    svg.appendChild(svgEl('line', {
      x1: 0, y1: 255, x2: 900, y2: 255, stroke: theme.semantic.landHighlight,
      'stroke-width': 2.5, 'stroke-dasharray': '10 8', opacity: 0.7,
    }));
    var continents = [
      'M85 88 L195 72 L245 128 L200 184 L138 192 L95 144 Z', // North America
      'M194 218 L254 228 L272 292 L228 394 L196 362 L182 282 Z', // South America
      'M404 92 L488 76 L508 134 L456 154 L410 138 Z', // Europe
      'M414 176 L502 172 L538 242 L492 356 L448 336 L422 252 Z', // Africa
      'M508 72 L752 68 L792 146 L724 206 L618 228 L536 196 L506 138 Z', // Asia
      'M676 314 L768 308 L786 368 L718 386 L672 356 Z', // Australia
    ];
    continents.forEach(function (d) {
      svg.appendChild(svgEl('path', {
        d: d, fill: theme.semantic.land, stroke: theme.ground, 'stroke-width': 3, 'stroke-linejoin': 'round',
      }));
    });
    if (opts.highlightEquator) {
      svg.appendChild(svgEl('rect', {
        x: 590, y: 234, width: 120, height: 42, rx: 12,
        fill: 'none', stroke: theme.semantic.landHighlight, 'stroke-width': 4,
      }));
    }
    return svg;
  }

  function earthTilt(opts) {
    opts = opts || {};
    var theme = opts.theme || _activeTheme;
    var tiltDeg = opts.tiltDeg === undefined ? 23.5 : opts.tiltDeg;
    var prog = opts.progress === undefined ? 1 : clamp(opts.progress, 0, 1);
    var preserve = opts.fit === 'cover' ? 'xMidYMid slice' : 'xMidYMid meet';
    var svg = svgEl('svg', { viewBox: '0 0 900 580', width: '100%', height: '100%', preserveAspectRatio: preserve, 'aria-label': 'Kemiringan Sumbu Bumi' });

    // Sun on the left
    var sunX = 140, sunY = 290;
    svg.appendChild(svgEl('circle', { cx: sunX, cy: sunY, r: 120, fill: theme.semantic.sun, opacity: 0.16 }));
    svg.appendChild(svgEl('circle', { cx: sunX, cy: sunY, r: 78, fill: theme.semantic.sun }));
    for (var r = 0; r < 12; r++) {
      var a = (r / 12) * Math.PI * 2;
      svg.appendChild(svgEl('line', {
        x1: fx(sunX + Math.cos(a) * 90), y1: fx(sunY + Math.sin(a) * 90),
        x2: fx(sunX + Math.cos(a) * 116), y2: fx(sunY + Math.sin(a) * 116),
        stroke: theme.semantic.sun, 'stroke-width': 6, 'stroke-linecap': 'round',
      }));
    }

    // Sunlight parallel rays
    if (opts.showRays !== false) {
      [175, 250, 325, 400].forEach(function (ry, idx) {
        var rp = clamp((prog - idx * 0.08) / 0.65, 0, 1);
        var xEnd = lerp(265, 495, easeOutCubic(rp));
        svg.appendChild(svgEl('line', {
          x1: 265, y1: ry, x2: fx(xEnd), y2: ry,
          stroke: theme.semantic.sun, 'stroke-width': 8, 'stroke-linecap': 'round', opacity: 0.88,
        }));
        if (rp > 0.25) {
          svg.appendChild(arrowheadPolygon([xEnd, ry], 0, 16, theme.semantic.sun));
        }
      });
    }

    // Earth on the right
    var ex = 665, ey = 295, er = 152;
    var activeTilt = tiltDeg * easeOutBack(clamp(prog * 1.25, 0, 1), 1.2);
    // Vertical reference axis
    svg.appendChild(svgEl('line', {
      x1: ex, y1: ey - 220, x2: ex, y2: ey + 215,
      stroke: theme.muted, 'stroke-width': 3, 'stroke-dasharray': '8 8', opacity: 0.65,
    }));

    var earthG = svgEl('g', { transform: 'translate(' + ex + ',' + ey + ') rotate(' + fx(activeTilt) + ')' });
    earthG.appendChild(svgEl('circle', {
      cx: 0, cy: 0, r: er, fill: theme.semantic.cold, stroke: theme.ink, 'stroke-width': 4,
    }));
    // Continents
    earthG.appendChild(svgEl('path', {
      d: 'M-82 -44 L-22 -64 L12 -22 L-16 26 L-76 18 Z M22 -52 L88 -38 L94 26 L36 38 L18 -8 Z M-36 42 L26 48 L12 104 L-44 88 Z',
      fill: theme.semantic.land, opacity: 0.92,
    }));
    // Latitude arcs
    earthG.appendChild(svgEl('ellipse', {
      cx: 0, cy: 0, rx: er, ry: 34, fill: 'none',
      stroke: opts.highlightEquator ? theme.semantic.landHighlight : '#FFFFFF',
      'stroke-width': opts.highlightEquator ? 5 : 2.5, opacity: opts.highlightEquator ? 1 : 0.55,
    }));
    // Tilt pole rod
    earthG.appendChild(svgEl('line', {
      x1: 0, y1: -er - 34, x2: 0, y2: er + 34,
      stroke: theme.ink, 'stroke-width': 5, 'stroke-linecap': 'round',
    }));
    earthG.appendChild(svgEl('circle', { cx: 0, cy: -er - 34, r: 9, fill: theme.accent }));
    svg.appendChild(earthG);

    // Angle arc + badge
    if (prog > 0.35) {
      svg.appendChild(svgEl('path', {
        d: 'M ' + ex + ' ' + (ey - 196) + ' A 196 196 0 0 1 ' + fx(ex + 78) + ' ' + fx(ey - 180),
        fill: 'none', stroke: theme.accent, 'stroke-width': 4, 'stroke-dasharray': '6 6',
      }));
      svg.appendChild(svgEl('rect', {
        x: ex + 58, y: ey - 248, width: 122, height: 48, rx: Math.min(theme.radius, 12),
        fill: theme.surface, stroke: theme.accent, 'stroke-width': 3,
      }));
      svg.appendChild(svgEl('text', {
        x: ex + 119, y: ey - 216, 'text-anchor': 'middle',
        'font-family': theme.fontMono, 'font-weight': 900, 'font-size': 28,
        fill: theme.accent, text: tiltDeg + '°',
      }));
    }
    return svg;
  }

  /* ===== Timeline Driver (window.UMP contract) ===== */

  function createTimeline(config) {
    config = config || {};
    var fps = config.fps || 30;
    var durationFrames = config.durationFrames || 300;
    var totalS = durationFrames / fps;
    var theme = config.theme || _activeTheme;
    var steppedFps = config.steppedFps !== undefined ? config.steppedFps : (theme.steppedFps || 0);
    var scenes = config.scenes || [];
    var anchorsByAction = {};
    var timelineData = null;

    var api = {
      width: 1080,
      height: 1920,
      fps: fps,
      durationFrames: durationFrames,
      ready: function () {
        var fontReady = (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve();
        var imgs = Array.prototype.slice.call(document.querySelectorAll('img')).map(function (img) {
          return img.complete ? Promise.resolve() : img.decode().catch(function () {});
        });
        return Promise.all([fontReady].concat(imgs)).then(function () { return true; });
      },
      setTimeline: function (tl) {
        timelineData = tl || null;
        anchorsByAction = {};
        if (tl && Array.isArray(tl.anchors)) {
          tl.anchors.forEach(function (a) {
            if (a && a.action_id) {
              anchorsByAction[a.action_id] = {
                id: a.id,
                action_id: a.action_id,
                word_id: a.word_id,
                at_ms: a.at_ms,
                frame: a.frame,
                time_s: a.at_ms / 1000,
              };
            }
          });
        }
      },
      seek: function (seconds) {
        var rawT = clamp(seconds, 0, totalS);
        var t = steppedFps ? stepTime(rawT, steppedFps) : rawT;
        var frame = Math.min(durationFrames - 1, Math.max(0, Math.round(t * fps)));
        if (_progressFill) {
          _progressFill.style.width = fx((rawT / totalS) * 100) + '%';
        }
        scenes.forEach(function (sc) {
          var elNode = sc.el || sc.root;
          if (!elNode) return;
          var start = sc.start === undefined ? 0 : sc.start;
          var end = sc.end === undefined ? totalS + 1 : sc.end;
          var on = rawT >= start && rawT < end;
          elNode.classList.toggle('is-active', on);
          var defaultFadeIn = start <= 0.001 ? 0 : 0.18;
          var env = on ? sceneEnvelope(rawT, start, end, sc.fadeIn === undefined ? defaultFadeIn : sc.fadeIn, sc.fadeOut === undefined ? 0.18 : sc.fadeOut) : 0;
          elNode.style.opacity = on ? fx(env) : '0';
          elNode.style.visibility = on ? 'visible' : 'hidden';
          if (on && typeof sc.onSeek === 'function') {
            sc.onSeek({
              t: t,
              rawT: rawT,
              localT: Math.max(0, t - start),
              localProgress: invLerp(start, end, t),
              frame: frame,
              progress: rawT / totalS,
              anchors: anchorsByAction,
              anchor: function (id, fbS) {
                return anchorsByAction[id] ? anchorsByAction[id].time_s : fbS;
              },
              theme: theme,
            });
          }
        });
        if (typeof config.onSeek === 'function') {
          config.onSeek({
            t: t,
            rawT: rawT,
            tMs: t * 1000,
            frame: frame,
            progress: rawT / totalS,
            timeline: timelineData,
            anchors: anchorsByAction,
            anchor: function (id, fbS) {
              return anchorsByAction[id] ? anchorsByAction[id].time_s : fbS;
            },
            theme: theme,
          });
        }
      },
    };
    global.UMP = api;
    try {
      api.seek(0);
    } catch (_err) {
      // Allow deferred scene DOM mutation when caller updates manually afterwards
    }
    return api;
  }

  /* ===== Living World & Explicit Camera Rig (No Auto-Animation) ===== */

  function createWorld(opts) {
    opts = opts || {};
    var root = opts.root || document.querySelector('.ump-canvas') || document.body;
    if (opts.style || !root.getAttribute('data-ump-style') || opts.debugZones !== undefined) {
      init(opts.style || root.getAttribute('data-ump-style') || 'flat-vector', Object.assign({}, opts, { root: root }));
    }

    var worldEl = el('div', { className: 'ump-world' });
    var screenLayer = el('div', { className: 'ump-screen-layer' });
    var subtitleZone = root.querySelector('.ump-zone-subtitle');
    if (subtitleZone) {
      root.insertBefore(worldEl, subtitleZone);
      root.insertBefore(screenLayer, subtitleZone);
    } else {
      root.appendChild(worldEl);
      root.appendChild(screenLayer);
    }

    var atmoHost = el('div', {
      className: 'ump-layer',
      'data-layer-id': '_atmosphere',
      'data-depth': '0',
      style: { zIndex: '0' },
    });
    worldEl.appendChild(atmoHost);

    var layers = [];
    var beats = [];
    var rawEvents = [];
    var holds = [];
    var seq = 0;
    var compiled = null;
    var DEFAULT_POSE = { x: 540, y: 960, zoom: 1, rot: 0 };

    function clonePose(p) {
      return { x: p.x, y: p.y, zoom: p.zoom, rot: p.rot };
    }

    function mergePose(base, patch) {
      patch = patch || {};
      return {
        x: patch.x === undefined ? base.x : Number(patch.x),
        y: patch.y === undefined ? base.y : Number(patch.y),
        zoom: patch.zoom === undefined ? base.zoom : Number(patch.zoom),
        rot: patch.rot === undefined ? base.rot : Number(patch.rot),
      };
    }

    function resolveEase(easeSpec) {
      if (typeof easeSpec === 'function') return easeSpec;
      if (easeSpec === 'linear') return function (u) { return clamp(u, 0, 1); };
      if (easeSpec === 'easeOutCubic') return easeOutCubic;
      if (easeSpec === 'easeOutBack') return easeOutBack;
      return easeInOutCubic;
    }

    function evalLinearEvents(evs, t) {
      if (!evs.length) return clonePose(DEFAULT_POSE);
      if (t <= evs[0].at) return clonePose(evs[0].pose);
      var lastIdx = evs.length - 1;
      if (t >= evs[lastIdx].at) return clonePose(evs[lastIdx].pose);
      var idx = 0;
      while (idx + 1 < evs.length && evs[idx + 1].at <= t) {
        idx += 1;
      }
      var curr = evs[idx];
      var next = evs[idx + 1];
      if (!next || next.kind === 'cut' || next.at <= curr.at) {
        return clonePose(curr.pose);
      }
      var ep = resolveEase(next.ease)(invLerp(curr.at, next.at, t));
      return {
        x: lerp(curr.pose.x, next.pose.x, ep),
        y: lerp(curr.pose.y, next.pose.y, ep),
        zoom: lerp(curr.pose.zoom, next.pose.zoom, ep),
        rot: lerp(curr.pose.rot, next.pose.rot, ep),
      };
    }

    function compileCamera() {
      var sortedRaw = rawEvents.slice().sort(function (a, b) {
        return (a.at - b.at) || (a.seq - b.seq);
      });
      var resolved = [];
      var prevPose = clonePose(DEFAULT_POSE);
      sortedRaw.forEach(function (ev) {
        var pose = mergePose(prevPose, ev.posePatch);
        resolved.push({
          at: ev.at,
          kind: ev.kind,
          rank: ev.kind === 'cut' ? 2 : 1,
          seq: ev.seq,
          pose: pose,
          ease: ev.ease,
        });
        prevPose = pose;
      });
      if (!resolved.length) {
        resolved.push({ at: 0, kind: 'cut', rank: 2, seq: 0, pose: clonePose(DEFAULT_POSE), ease: 'linear' });
      }
      var sortedHolds = holds.slice().sort(function (a, b) {
        return a.from - b.from;
      });
      var combined = resolved.slice();
      sortedHolds.forEach(function (h) {
        var holdPose = h.posePatch
          ? mergePose(evalLinearEvents(resolved, h.from), h.posePatch)
          : evalLinearEvents(resolved, h.from);
        var hasCutAtStart = resolved.some(function (ev) {
          return ev.kind === 'cut' && Math.abs(ev.at - h.from) < 1e-6;
        });
        combined = combined.filter(function (ev) {
          return !(ev.kind === 'key' && ev.at > h.from + 1e-6 && ev.at < h.to - 1e-6);
        });
        combined.push({
          at: h.from,
          kind: hasCutAtStart ? 'cut' : 'key',
          rank: hasCutAtStart ? 2 : 1,
          seq: 1000000 + combined.length,
          pose: clonePose(holdPose),
          ease: 'linear',
        });
        combined.push({
          at: h.to,
          kind: 'hold_end',
          rank: 0,
          seq: 1000000 + combined.length + 1,
          pose: clonePose(holdPose),
          ease: 'linear',
        });
      });
      combined.sort(function (a, b) {
        return (a.at - b.at) || (a.rank - b.rank) || (a.seq - b.seq);
      });
      compiled = combined;
      return compiled;
    }

    var camera = {
      key: function (at, pose, kOpts) {
        rawEvents.push({
          seq: seq++,
          at: Number(at || 0),
          kind: 'key',
          posePatch: pose || {},
          ease: (kOpts && kOpts.ease) || 'easeInOutCubic',
        });
        compiled = null;
        return camera;
      },
      cut: function (at, pose) {
        rawEvents.push({
          seq: seq++,
          at: Number(at || 0),
          kind: 'cut',
          posePatch: pose || {},
          ease: 'linear',
        });
        compiled = null;
        return camera;
      },
      hold: function (from, to, meta) {
        if (typeof from !== 'number' || typeof to !== 'number' || isNaN(from) || isNaN(to) || to <= from) {
          throw new Error('UMP camera.hold(from, to, { change }) requires numeric to > from');
        }
        if (!meta || typeof meta !== 'object' || typeof meta.change !== 'string' || !meta.change.trim()) {
          throw new Error('UMP camera.hold requires non-empty { change: "..." } describing what changes inside the frame');
        }
        holds.push({
          from: from,
          to: to,
          change: meta.change.trim(),
          posePatch: meta.pose || null,
        });
        compiled = null;
        return camera;
      },
      evaluate: function (t) {
        var evs = compiled || compileCamera();
        return evalLinearEvents(evs, Number(t || 0));
      },
      getShots: function () {
        return {
          keys: rawEvents.map(function (ev) {
            return { at: ev.at, kind: ev.kind, pose: ev.posePatch, ease: ev.ease };
          }),
          holds: holds.map(function (h) {
            return { from: h.from, to: h.to, change: h.change };
          }),
        };
      },
    };

    function applyCamera(cam) {
      layers.forEach(function (ly) {
        var dx = (540 - cam.x) * ly.depth;
        var dy = (960 - cam.y) * ly.depth;
        var sc = Math.max(0.1, 1 + (cam.zoom - 1) * ly.depth);
        var rot = cam.rot * ly.depth;
        ly.el.style.transform =
          'scale(' + fx(sc) + ') rotate(' + fx(rot) + 'deg) translate(' + fx(dx) + 'px,' + fx(dy) + 'px)';
      });
    }

    var world = {
      root: root,
      worldEl: worldEl,
      screenLayer: screenLayer,
      camera: camera,
      atmosphere: function (kind, aOpts) {
        aOpts = aOpts || {};
        if (aOpts.replace) {
          atmoHost.innerHTML = '';
        }
        var node = el('div', {
          id: aOpts.id || undefined,
          className: 'ump-layer ump-atmo-' + String(kind || 'tropical') + (aOpts.className ? ' ' + aOpts.className : ''),
          style: Object.assign({
            zIndex: String(aOpts.zIndex === undefined ? 0 : aOpts.zIndex),
            opacity: aOpts.opacity === undefined ? '1' : String(aOpts.opacity),
          }, aOpts.style || {}),
        });
        atmoHost.appendChild(node);
        return node;
      },
      layer: function (lOpts) {
        lOpts = lOpts || {};
        var depth = lOpts.depth === undefined ? 1 : Number(lOpts.depth);
        var zIndex = lOpts.zIndex !== undefined ? lOpts.zIndex : (10 + layers.length);
        var id = lOpts.id || ('layer-' + layers.length);
        var node = el('div', {
          id: lOpts.id || undefined,
          className: 'ump-layer' + (lOpts.className ? ' ' + lOpts.className : ''),
          'data-layer-id': id,
          'data-depth': String(depth),
          style: Object.assign({ zIndex: String(zIndex) }, lOpts.style || {}),
        });
        worldEl.appendChild(node);
        layers.push({ id: id, depth: depth, el: node });
        return node;
      },
      beatGroup: function (id) {
        var groupId = String(id || ('group-' + beats.length));
        var nodes = [];
        return {
          id: groupId,
          nodes: nodes,
          add: function (layerNode, childEl) {
            if (!childEl) return childEl;
            if (childEl.setAttribute) {
              childEl.setAttribute('data-beat-group', groupId);
            }
            if (childEl.style) {
              childEl.style.opacity = '0';
              childEl.style.visibility = 'hidden';
            }
            if (layerNode && typeof layerNode.appendChild === 'function') {
              layerNode.appendChild(childEl);
            }
            nodes.push(childEl);
            return childEl;
          },
        };
      },
      beat: function (bOpts) {
        bOpts = bOpts || {};
        var rec = {
          start: bOpts.start === undefined ? 0 : Number(bOpts.start),
          end: bOpts.end === undefined ? 1e9 : Number(bOpts.end),
          el: bOpts.el || null,
          group: bOpts.group || null,
          fadeIn: bOpts.fadeIn,
          fadeOut: bOpts.fadeOut,
          onSeek: bOpts.onSeek || null,
        };
        beats.push(rec);
        return rec;
      },
      getHolds: function () {
        return camera.getShots().holds;
      },
      mountTimeline: function (tConfig) {
        tConfig = tConfig || {};
        var userOnSeek = tConfig.onSeek;
        var tlConfig = Object.assign({}, tConfig, {
          onSeek: function (ctx) {
            var cam = camera.evaluate(ctx.t);
            applyCamera(cam);
            beats.forEach(function (b) {
              var on = ctx.rawT >= b.start && ctx.rawT < b.end;
              var targets = [];
              if (b.el) targets.push(b.el);
              if (b.group) {
                var grpNodes = Array.isArray(b.group)
                  ? b.group
                  : (Array.isArray(b.group.nodes) ? b.group.nodes : []);
                for (var gi = 0; gi < grpNodes.length; gi += 1) {
                  if (grpNodes[gi] && targets.indexOf(grpNodes[gi]) === -1) {
                    targets.push(grpNodes[gi]);
                  }
                }
              }
              if (targets.length) {
                var defaultFi = b.start <= 0.001 ? 0 : 0.18;
                var env = on ? sceneEnvelope(ctx.rawT, b.start, b.end, b.fadeIn === undefined ? defaultFi : b.fadeIn, b.fadeOut === undefined ? 0.18 : b.fadeOut) : 0;
                for (var ti = 0; ti < targets.length; ti += 1) {
                  var node = targets[ti];
                  if (node.classList) node.classList.toggle('is-active', on);
                  if (node.style) {
                    node.style.opacity = on ? fx(env) : '0';
                    node.style.visibility = on ? 'visible' : 'hidden';
                  }
                }
              }
              if (on && typeof b.onSeek === 'function') {
                b.onSeek({
                  t: ctx.t,
                  rawT: ctx.rawT,
                  localT: Math.max(0, ctx.t - b.start),
                  localProgress: invLerp(b.start, b.end, ctx.t),
                  frame: ctx.frame,
                  progress: ctx.progress,
                  anchors: ctx.anchors,
                  anchor: ctx.anchor,
                  camera: cam,
                  theme: ctx.theme,
                });
              }
            });
            if (typeof userOnSeek === 'function') {
              userOnSeek(Object.assign({}, ctx, { camera: cam }));
            }
          },
        });
        var api = createTimeline(tlConfig);
        api.world = world;
        api.getHolds = world.getHolds;
        api.seek(0);
        return api;
      },
    };
    return world;
  }

  global.UMPKit = {
    version: '2.3.1',
    SAFE_ZONES: SAFE_ZONES,
    THEMES: THEMES,
    getTheme: getTheme,
    init: init,
    createScene: createScene,
    createWorld: createWorld,
    icon: icon,
    badge: badge,
    statCard: statCard,
    compareCards: compareCards,
    stepper: stepper,
    calloutPin: calloutPin,
    curvedArrow: curvedArrow,
    flowBand: flowBand,
    barChart: barChart,
    donutChart: donutChart,
    thermometer: thermometer,
    map: {
      indonesia: mapIndonesia,
      asiaAustralia: mapAsiaAustralia,
      world: mapWorld,
    },
    science: {
      earthTilt: earthTilt,
    },
    anim: {
      clamp: clamp,
      lerp: lerp,
      invLerp: invLerp,
      smoothstep: smoothstep,
      easeOutCubic: easeOutCubic,
      easeInOutCubic: easeInOutCubic,
      easeOutBack: easeOutBack,
      stagger: stagger,
      stepTime: stepTime,
      sceneEnvelope: sceneEnvelope,
      countTo: countTo,
      seededRand: seededRand,
    },
    createTimeline: createTimeline,
  };
})(window);

