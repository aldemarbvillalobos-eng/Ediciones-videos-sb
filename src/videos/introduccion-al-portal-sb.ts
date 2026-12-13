import type { Caption } from "@remotion/captions";
import { Edit } from "../engine/types";
import captions from "../../public/procesados/introduccion-al-portal-sb/v2/captions.json";

// Introduccion_al_Portal_SB.mp4: grabación de pantalla del portal (1784×1080, 30 fps, 14:24) con voz en off.
// Versión 2 (el cliente pidió aplicar las mejoras del análisis):
//  - Máster `v2/master.mp4` (ai/condense_pauses.py): logo SB sobre la barra del navegador, audio limpio (DeepFilterNet3,
//    −16 LUFS) y pausas de ≥0,45 s aceleradas ×8 en su parte central, con 0,14 s de aire normal a cada lado.
//    Así no se corta ninguna acción en pantalla ni ninguna palabra. 864,5 s → 807,1 s.
//  - Subtítulos: transcripción de Whisper palabra a palabra, remapeada a la nueva línea de tiempo.
//    Correcciones: «oír a la sección» → «ir a la sección» y «Sensation Brand» → «Sensation Brands».
//  - Capítulos según la narración. Tiempos en segundos del máster v2; el original va en el comentario.
// Sin cortes de palabras ni muletillas, para no alterar el discurso.
export const introduccionAlPortalSb: Edit = {
  src: "procesados/introduccion-al-portal-sb/v2/master.mp4",
  fps: 30,
  width: 1784,
  height: 1080,
  intro: { kicker: "Portal Sensation Brands", title: "Introducción al portal" },
  outro: {},
  watermark: false, // el logo va en la placa de la barra del navegador (máster)
  introTransitionF: 18,
  keywords: ["QR", "WhatsApp", "dashboard"],
  captionsPosition: "bottom",
  captionsBoxOpacity: 0.86,
  segments: [{ start: 0, end: 807.1 }],
  overlays: [
    { type: "chapter", at: 1.0, dur: 3.6, title: "Inicio de sesión" }, // original 00:00.6
    { type: "chapter", at: 79.7, dur: 3.6, title: "Pantalla de inicio y barra superior" }, // original 01:24.2
    { type: "chapter", at: 127.17, dur: 3.6, title: "Dashboard, registro, pedidos y semana" }, // original 02:15.5
    { type: "chapter", at: 244.43, dur: 3.6, title: "Mi página personal" }, // original 04:21.0
    { type: "chapter", at: 409.13, dur: 3.6, title: "Próximas actividades y novedades" }, // original 07:15.0
    { type: "chapter", at: 482.07, dur: 3.6, title: "Números del mes" }, // original 08:33.0
    { type: "chapter", at: 586.93, dur: 3.6, title: "Acción prioritaria" }, // original 10:25.0
    { type: "chapter", at: 630.7, dur: 3.6, title: "Centro de conocimiento" }, // original 11:13.0
    { type: "chapter", at: 686.4, dur: 3.6, title: "Tarjeta de presentación" }, // original 12:13.0
    { type: "chapter", at: 739.3, dur: 3.6, title: "Pedido abierto y eventos activos" }, // original 13:11.0
  ],
  captions: captions as Caption[],
};
