import Editor, { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";

// Par défaut, @monaco-editor/react télécharge Monaco depuis un CDN.
// On utilise plutôt la version installée par npm, dont le numéro est fixé.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });

interface Props {
  code: string;
  surChangement: (code: string) => void;
}

export function EditeurCode({ code, surChangement }: Props) {
  return (
    <Editor
      language="python"
      theme="vs-dark"
      value={code}
      onChange={(valeur) => surChangement(valeur ?? "")}
      loading="Chargement de l'éditeur…"
      options={{
        ariaLabel: "Éditeur de code Python",
        automaticLayout: true,
        fontSize: 14,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        tabSize: 4,
      }}
    />
  );
}
