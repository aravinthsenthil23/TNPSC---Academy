import { SafeMarkdownHtml } from "@/components/common/SafeMarkdownHtml";

const tamil = /[\u0B80-\u0BFF]/u;
const accentTamil = "[font-family:'Noto_Sans_Tamil',sans-serif] leading-[1.75]";

export function hasQuestionMath(text: string) {
  return /\$\$[\s\S]+?\$\$|\$[^$\n]+\$|\\\([^\n]+?\\\)|\\\[[\s\S]+?\\\]/.test(text);
}

function normalizeMath(text: string) {
  return text
    .replace(/\\\[([\s\S]+?)\\\]/g, (_, math: string) => `$$${math}$$`)
    .replace(/\\\(([^\n]+?)\\\)/g, (_, math: string) => `$${math}$`);
}

type LanguageBlock = { language: "en" | "ta" | undefined; text: string };

function languageBlocks(text: string): LanguageBlock[] {
  const blocks: LanguageBlock[] = [];
  let displayMath = false;
  for (const line of text.split("\n")) {
    const last = blocks.at(-1);
    const plain = line.replace(/\$\$.*?\$\$|\$[^$]+\$/g, "");
    const startsDisplay = (line.match(/\$\$/g)?.length ?? 0) % 2 === 1;
    const firstTamil = plain.search(tamil);
    const englishLead = firstTamil > 0 && !line.includes("$")
      && /[.!?;:]\s*$/.test(plain.slice(0, firstTamil))
      && (plain.slice(0, firstTamil).match(/\b[A-Za-z]{2,}\b/g)?.length ?? 0) >= 2;
    if (!displayMath && englishLead) {
      const prefix = plain.slice(0, firstTamil).trimEnd();
      if (last?.language === "en") last.text += "\n" + prefix;
      else blocks.push({ language: "en", text: prefix });
      blocks.push({ language: "ta", text: plain.slice(firstTamil) });
    } else {
      const language = displayMath || startsDisplay ? last?.language : firstTamil >= 0 ? "ta"
        : /\b[A-Za-z]{2,}\b/.test(plain) ? "en" : last?.language;
      if (last && last.language === language) last.text += "\n" + line;
      else blocks.push({ language, text: line });
    }
    if (startsDisplay) displayMath = !displayMath;
  }
  return blocks.filter((block) => block.text.trim());
}

export function QuestionText({ text, layout = "stack" }: { text: string; layout?: "stack" | "split" }) {
  const blocks = languageBlocks(normalizeMath(text));
  const render = ({ language, text: content }: LanguageBlock) => {
    const languageClass = language === "ta" ? accentTamil : "";
    return hasQuestionMath(content)
      ? <div lang={language} className={languageClass}><SafeMarkdownHtml markdown={content.trim()} className="min-w-0 overflow-x-auto" /></div>
      : <span lang={language} className={"whitespace-pre-wrap break-words " + languageClass}>{content.trim()}</span>;
  };
  if (blocks.length <= 1) return render(blocks[0] ?? { language: undefined, text });

  const parallel = layout === "split" && blocks.length === 2
    && blocks.every((block) => block.language)
    && blocks[0].language !== blocks[1].language;
  return (
    <div className={parallel ? "grid min-w-0 gap-2 2xl:grid-cols-2 2xl:gap-5" : "grid min-w-0 gap-2"}>
      {blocks.map((block, index) => <div key={index} className="min-w-0">{render(block)}</div>)}
    </div>
  );
}
