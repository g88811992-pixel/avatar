import Editor, { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";
import { useEffect, useLayoutEffect, useState } from "react";

// Par défaut, @monaco-editor/react télécharge Monaco depuis un CDN.
// On utilise plutôt la version installée par npm, dont le numéro est fixé.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });

// Couleurs de l'éditeur, accordées à celles de la page (voir style.css)
monaco.editor.defineTheme("tuteur", {
  base: "vs",
  inherit: true,
  rules: [
    { token: "keyword", foreground: "1f5f99", fontStyle: "bold" },
    { token: "string", foreground: "8a5a00" },
    { token: "number", foreground: "a3341f" },
    { token: "comment", foreground: "68717d" },
  ],
  colors: {
    "editor.background": "#ffffff",
    "editor.foreground": "#17202b",
    "editorLineNumber.foreground": "#8b939e",
    "editorLineNumber.activeForeground": "#17202b",
    "editor.lineHighlightBackground": "#f5f6f7",
    "editor.lineHighlightBorder": "#00000000",
    "editorOverviewRuler.border": "#00000000",
  },
});

interface Props {
  code: string;
  titre: string;
  /** Absent : l'éditeur est en lecture seule. */
  surChangement?: (code: string) => void;
  /** Numéros des lignes à surligner, à partir de 1. */
  lignes?: number[];
}

const AUCUNE_LIGNE: number[] = [];

export function EditeurCode({
  code,
  titre,
  surChangement,
  lignes = AUCUNE_LIGNE,
}: Props) {
  const [editeur, setEditeur] =
    useState<monaco.editor.IStandaloneCodeEditor | null>(null);

  // Un code venu d'ailleurs (image importée) va remplacer celui de l'éditeur. Cette
  // étape le sépare des dernières frappes : Ctrl+Z rend l'ancien code en entier
  useLayoutEffect(() => {
    if (editeur && editeur.getValue() !== code) editeur.pushUndoStop();
  }, [editeur, code]);

  useEffect(() => {
    if (!editeur || lignes.length === 0) return;
    const surlignage = editeur.createDecorationsCollection(
      lignes.map((ligne) => ({
        range: new monaco.Range(ligne, 1, ligne, 1),
        options: {
          isWholeLine: true,
          className: "ligne-en-cause",
          linesDecorationsClassName: "marge-en-cause",
        },
      })),
    );
    editeur.revealLineInCenterIfOutsideViewport(Math.min(...lignes));
    return () => surlignage.clear();
  }, [editeur, lignes]);

  return (
    <Editor
      language="python"
      theme="tuteur"
      value={code}
      onChange={(valeur) => surChangement?.(valeur ?? "")}
      onMount={setEditeur}
      loading="Chargement de l'éditeur…"
      options={{
        ariaLabel: titre,
        automaticLayout: true,
        fontSize: 15,
        lineHeight: 24,
        hideCursorInOverviewRuler: true,
        minimap: { enabled: false },
        padding: { top: 12, bottom: 12 },
        readOnly: !surChangement,
        scrollBeyondLastLine: false,
        tabSize: 4,
      }}
    />
  );
}
