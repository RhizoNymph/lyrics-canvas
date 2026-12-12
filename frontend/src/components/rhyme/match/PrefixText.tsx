import { prefixSplit } from '@/lib/rhyme/match';

interface Props {
  text: string;
  /** Shared leading letters (spelling prefix mode); null / absent = plain text. */
  letters: number | null | undefined;
}

/** A candidate's text with its shared spelling prefix highlighted. */
export default function PrefixText({ text, letters }: Props) {
  const split = prefixSplit(text, letters);
  if (split === null) return <>{text}</>;
  return (
    <>
      <mark
        data-prefix={letters ?? undefined}
        title={`Shares the first ${letters} letters`}
        style={{ background: 'rgba(250, 204, 21, 0.25)', color: '#fde68a', borderRadius: 2, padding: 0 }}
      >
        {split.lead}
      </mark>
      {split.rest}
    </>
  );
}
