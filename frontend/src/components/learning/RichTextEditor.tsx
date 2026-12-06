import { useEffect, useState } from "react";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { Table } from "@tiptap/extension-table";
import { TableRow } from "@tiptap/extension-table-row";
import { TableCell } from "@tiptap/extension-table-cell";
import { TableHeader } from "@tiptap/extension-table-header";
import Image from "@tiptap/extension-image";
import Highlight from "@tiptap/extension-highlight";
import {
  Bold,
  Code,
  Eye,
  Heading2,
  Heading3,
  Highlighter,
  Image as ImageIcon,
  Italic,
  List,
  ListOrdered,
  Quote,
  Redo2,
  Sigma,
  Table as TableIcon,
  Undo2,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { SafeRichHtml } from "@/components/learning/SafeRichHtml";

interface RichTextEditorProps {
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
  editorKey?: string;
  lang?: "en" | "ta";
  minHeightClass?: string;
}

export function RichTextEditor({
  value,
  onChange,
  placeholder = "Write TNPSC study notes here...",
  editorKey = "default",
  lang = "en",
  minHeightClass = "min-h-[300px]",
}: RichTextEditorProps) {
  const [showPreview, setShowPreview] = useState(false);
  const [imagePromptOpen, setImagePromptOpen] = useState(false);
  const [imageUrl, setImageUrl] = useState("");
  const [mathPromptOpen, setMathPromptOpen] = useState(false);
  const [mathLatex, setMathLatex] = useState("a^2 + b^2 = c^2");

  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: { levels: [2, 3, 4] },
      }),
      Highlight.configure({ multicolor: false }),
      Image.configure({ inline: false, allowBase64: false }),
      Table.configure({ resizable: false }),
      TableRow,
      TableHeader,
      TableCell,
    ],
    content: value || "<p></p>",
    editorProps: {
      attributes: {
        class: `prose prose-slate dark:prose-invert max-w-none focus:outline-none p-4 ${minHeightClass} ${
          lang === "ta" ? "font-tamil" : ""
        }`,
        "aria-label": placeholder,
        lang,
      },
    },
    onUpdate: ({ editor: inst }) => {
      onChange(inst.getHTML());
    },
  });

  useEffect(() => {
    if (!editor) return;
    if (editor.getHTML() !== value) {
      editor.commands.setContent(value || "<p></p>", { emitUpdate: false });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editorKey, editor]);

  const insertImage = () => {
    if (!editor || !imageUrl.trim()) return;
    editor.chain().focus().setImage({ src: imageUrl.trim(), alt: "Study diagram" }).run();
    setImageUrl("");
    setImagePromptOpen(false);
  };

  const insertMath = () => {
    if (!editor || !mathLatex.trim()) return;
    editor.chain().focus().insertContent(` $$${mathLatex.trim()}$$ `).run();
    setMathPromptOpen(false);
  };

  return (
    <div className="rounded-lg border bg-card">
      <div className="flex flex-wrap items-center gap-1 border-b bg-muted/40 p-2">
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("heading", { level: 2 }) ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}
          title="Heading 2"
        >
          <Heading2 className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("heading", { level: 3 }) ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleHeading({ level: 3 }).run()}
          title="Heading 3"
        >
          <Heading3 className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("bold") ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleBold().run()}
          title="Bold"
        >
          <Bold className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("italic") ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleItalic().run()}
          title="Italic"
        >
          <Italic className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("highlight") ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleHighlight().run()}
          title="Highlight Key Point"
        >
          <Highlighter className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("bulletList") ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleBulletList().run()}
          title="Bullet List"
        >
          <List className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("orderedList") ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleOrderedList().run()}
          title="Ordered List"
        >
          <ListOrdered className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("blockquote") ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleBlockquote().run()}
          title="Callout / Key Definition"
        >
          <Quote className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() =>
            editor?.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run()
          }
          title="Insert Comparison Table"
        >
          <TableIcon className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant={editor?.isActive("codeBlock") ? "secondary" : "ghost"}
          onClick={() => editor?.chain().focus().toggleCodeBlock().run()}
          title="Code / Formula Block"
        >
          <Code className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() => setMathPromptOpen((v) => !v)}
          title="Insert LaTeX Formula"
        >
          <Sigma className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() => setImagePromptOpen((v) => !v)}
          title="Insert Diagram Image URL"
        >
          <ImageIcon className="h-4 w-4" />
        </Button>
        <div className="mx-1 h-4 w-px bg-border" />
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() => editor?.chain().focus().undo().run()}
          disabled={!editor?.can().undo()}
          title="Undo"
        >
          <Undo2 className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() => editor?.chain().focus().redo().run()}
          disabled={!editor?.can().redo()}
          title="Redo"
        >
          <Redo2 className="h-4 w-4" />
        </Button>
        <div className="ml-auto flex items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant={showPreview ? "secondary" : "outline"}
            onClick={() => setShowPreview((v) => !v)}
          >
            <Eye className="mr-1.5 h-3.5 w-3.5" />
            {showPreview ? "Edit" : "Live KaTeX Preview"}
          </Button>
        </div>
      </div>

      {imagePromptOpen && (
        <div className="flex flex-wrap items-center gap-2 border-b bg-muted/20 p-2 text-xs">
          <input
            type="url"
            value={imageUrl}
            onChange={(e) => setImageUrl(e.target.value)}
            placeholder="https://... verified image URL"
            className="flex-1 rounded border bg-background px-2 py-1"
          />
          <Button type="button" size="sm" onClick={insertImage}>
            Insert Image
          </Button>
        </div>
      )}

      {mathPromptOpen && (
        <div className="flex flex-wrap items-center gap-2 border-b bg-muted/20 p-2 text-xs">
          <input
            type="text"
            value={mathLatex}
            onChange={(e) => setMathLatex(e.target.value)}
            placeholder="LaTeX expression e.g. \frac{P \times N \times R}{100}"
            className="flex-1 rounded border bg-background px-2 py-1 font-mono"
          />
          <Button type="button" size="sm" onClick={insertMath}>
            Insert LaTeX Formula
          </Button>
        </div>
      )}

      {showPreview ? (
        <div className={`p-4 ${minHeightClass} ${lang === "ta" ? "font-tamil" : ""}`}>
          <SafeRichHtml htmlContent={value || "<p>No content yet.</p>"} />
        </div>
      ) : (
        <EditorContent editor={editor} />
      )}
    </div>
  );
}

