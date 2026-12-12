import { useState, useRef, useEffect, useCallback } from 'react';
import type { CSSProperties, KeyboardEvent as ReactKeyboardEvent } from 'react';
import { nlpApi } from '@/api/client';
import { useCanvasStore } from '@/stores/canvasStore';
import { useUIStore } from '@/stores/uiStore';
import { SNIPPET_TYPE_COLORS } from '@/types';
import type { SnippetType, GridData, Snippet } from '@/types';
import type { SnippetUpdateBody } from '@/api/placements';
import type { Score } from '@/types/score';
import { CELL_WIDTH, CELL_HEIGHT, PADDING, HEADER_HEIGHT, COUNT_COLUMN_WIDTH } from './gridConstants';
import GridRow, { ROW_CONTROLS_WIDTH } from './GridRow';
import {
  initEditorState,
  gridLineForRow,
  setActiveRow as setActiveRowState,
  typeLine,
  insertRow,
  deleteRow,
  splitRow,
  joinWithPrevious,
  joinWithNext,
  moveChunkInRow,
  insertRestInRow,
  removeCellsInRow,
  reorderRows,
  mergeSyllabified,
  needsSyllabify,
  rawTextForSave,
  nudgeSelection,
  replaceGridData,
} from './editorState';
import type { CellSelection, EditorRowsState } from './editorState';
import { rowKeyAction } from './editorKeys';
import { registerEditorBridge } from './editorBridge';
import RecordButton from '@/components/voice/RecordButton';
import RecordingsSection from '@/components/voice/RecordingsSection';
import ScoreExportMenu from '@/components/score/ScoreExportMenu';
import ScoreDraftDialog from '@/components/score/ScoreDraftDialog';
import StaffEditor from '@/components/score/StaffEditor';
import { usePlayback } from '@/components/score/usePlayback';
import { EDITOR_STAFF } from '@/components/score/staffGeometry';
import { localGridDrafter } from '@/lib/scoreTools/drafter';
import { NO_SCORE, ScoreInvalid, ScoreSaveError, commitTrack, emptyHistory, followGrid, reconcile, record, redo, undo } from '@/lib/score';
import type { History, ScoreTrack } from '@/lib/score';
import EditorBankMenu from '@/components/wordBank/EditorBankMenu';
import { isAddSelectionShortcut, selectedFieldText } from '@/lib/wordBank';
import { useWordBankStore } from '@/stores/wordBankStore';
import { useNavigate } from 'react-router-dom';
import { alsoOnText, otherCanvases } from '@/lib/placements';
import { displayText } from '@/lib/grid';
import { isRhymeMapShortcut } from '@/lib/rhyme/map';
import type { MapSelection } from '@/lib/rhyme/map';
import RhymeMapStrip from './rhymeMap/RhymeMapStrip';
import { selectionMenuItems } from './rhymeMap/selectionMenu';
import { useEditorRhymeMap } from './rhymeMap/useEditorRhymeMap';

const SYLLABIFY_DEBOUNCE_MS = 300;

/**
 * Where the editor sits. `canvas`: a fixed overlay over the snippet's card, scaled with canvas zoom and
 * the card's scale. `inline`: in normal flow inside a list row, full row width, scale 1.
 */
export type EditorPlacement =
  | {
      kind: 'canvas';
      viewport: { x: number; y: number; zoom: number };
      containerRef: React.RefObject<HTMLDivElement | null>;
    }
  | { kind: 'inline' };

interface Props {
  snippetId: string;
  placement: EditorPlacement;
}

/** One entry of the editor's local undo history: rows, score and view together (the rest link ties them). */
interface EditorSnapshot {
  rows: EditorRowsState;
  track: ScoreTrack;
  scoreView: boolean;
}

/** The snippet's stored score carried onto the editor's rows (reconciled: unmatched rows lose their notes). */
function initTrack(snippet: Snippet | undefined, grid: GridData | null): ScoreTrack {
  const score = snippet?.score ?? null;
  if (snippet === undefined || score === null) return NO_SCORE;
  try {
    const carried = reconcile(score, snippet.grid_data, grid);
    return { score: carried, base: { score: carried, grid } };
  } catch (error) {
    if (!(error instanceof ScoreInvalid)) throw error;
    console.warn('score editor: the stored score does not fit the stored grid; editing without it', { snippetId: snippet.id, reason: error.reason });
    return NO_SCORE;
  }
}

function isTextTarget(target: EventTarget | null): boolean {
  const tag = target instanceof HTMLElement ? target.tagName : '';
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
}

export default function InlineGridEditor({ snippetId, placement }: Props) {
  const { canvasId, snippets, updateSnippet, snippetScales } = useCanvasStore();
  const navigate = useNavigate();
  const { closeEditor } = useUIStore();
  const snippet = snippets.get(snippetId);
  const snippetScale = snippetScales.get(snippetId) || 1;

  const [rows, setRows] = useState<EditorRowsState>(() =>
    initEditorState(snippet?.raw_text ?? '', snippet?.grid_data ?? null),
  );
  const { lines, activeRow, caret } = rows;
  const joinedText = lines.join('\n');
  const [selection, setSelection] = useState<CellSelection | null>(null);
  const [snippetType, setSnippetType] = useState<SnippetType>(snippet?.snippet_type || 'freestyle');
  const [hoveredRow, setHoveredRow] = useState(-1);
  /** The selection menu: "Add to word bank" (text in the active row) and "Rhymes in these lines". */
  const [selectionMenu, setSelectionMenu] = useState<{ x: number; y: number; text: string | null; map: MapSelection } | null>(null);
  const closeSelectionMenu = useCallback(() => setSelectionMenu(null), []);
  /** Rhyme map overlay: row span (shift-click across rows), cell colours, re-run on edits (rhymeMap/). */
  const rhymeMap = useEditorRhymeMap(snippetId, rows);
  const keepsOpenRef = useRef(rhymeMap.keepsOpen);
  keepsOpenRef.current = rhymeMap.keepsOpen;

  const editorRef = useRef<HTMLDivElement>(null);
  const inputRefs = useRef<Map<number, HTMLInputElement>>(new Map());
  const debounceTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isSaving = useRef(false);
  const rowsRef = useRef(rows);
  rowsRef.current = rows;
  const snippetTypeRef = useRef(snippetType);
  snippetTypeRef.current = snippetType;

  const setActiveRow = useCallback((row: number) => setRows((prev) => setActiveRowState(prev, row)), []);

  // ---- Musical mode: the score follows the grid (rest link), Grid / Staff view, local undo ----
  const [track, setTrackState] = useState<ScoreTrack>(() => initTrack(snippet, rows.gridData));
  const trackRef = useRef(track);
  const setTrack = useCallback((next: ScoreTrack) => {
    trackRef.current = next;
    setTrackState(next);
  }, []);
  const [scoreView, setScoreViewState] = useState<boolean>(() => snippet?.score_view === true && track.score !== null);
  const scoreViewRef = useRef(scoreView);
  const setScoreView = useCallback((next: boolean) => {
    scoreViewRef.current = next;
    setScoreViewState(next);
  }, []);
  const [draftOpen, setDraftOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const history = useRef<History<EditorSnapshot>>(emptyHistory());
  /** The grid the track was last computed for, and the last rows the score accepted. */
  const trackedGrid = useRef<GridData | null>(rows.gridData);
  const lastGoodRows = useRef(rows);
  const playback = usePlayback(track.score);

  useEffect(() => {
    if (notice === null) return;
    const id = setTimeout(() => setNotice(null), 4000);
    return () => clearTimeout(id);
  }, [notice]);

  // Grid edits move the staff: rest-only edits shift notes, other changes reconcile (lib/score/track.ts).
  useEffect(() => {
    const prev = trackedGrid.current;
    const next = rows.gridData;
    if (prev === next) {
      lastGoodRows.current = rows;
      return;
    }
    const result = followGrid(trackRef.current, prev, next);
    if (result.kind === 'refused') {
      console.warn('score editor: grid edit refused by the score', { snippetId, reason: result.error.reason });
      setNotice('That would push the score past its maximum length; undone.');
      setRows(lastGoodRows.current);
      return;
    }
    trackedGrid.current = result.kind === 'followed' ? result.grid : next;
    if (result.kind === 'followed') {
      setTrack(result.track);
      if (result.grid !== next) setRows((p) => replaceGridData(p, result.grid));
    }
    lastGoodRows.current = rows;
  }, [rows, snippetId, setTrack]);

  const snapshot = (): EditorSnapshot => ({ rows: rowsRef.current, track: trackRef.current, scoreView: scoreViewRef.current });
  /** Record the current state before a change the user may want to undo (not typing: inputs undo natively). */
  const checkpoint = () => {
    history.current = record(history.current, snapshot());
  };
  const restore = (snap: EditorSnapshot) => {
    trackedGrid.current = snap.rows.gridData;
    setRows(snap.rows);
    setTrack(snap.track);
    setScoreView(snap.scoreView);
    setSelection(null);
  };
  const undoLocal = () => {
    const step = undo(history.current, snapshot());
    if (!step) return;
    history.current = step.history;
    restore(step.value);
  };
  const redoLocal = () => {
    const step = redo(history.current, snapshot());
    if (!step) return;
    history.current = step.history;
    restore(step.value);
  };

  /** Put a score in place (staff edit, draft): it becomes the base and the grid takes its rests. */
  const commitScore = (score: Score | null): boolean => {
    let committed: ReturnType<typeof commitTrack>;
    try {
      committed = commitTrack(score, rowsRef.current.gridData);
    } catch (error) {
      if (!(error instanceof ScoreInvalid)) throw error;
      setNotice('That score does not fit the current lines; make it again.');
      return false;
    }
    setTrack(committed.track);
    trackedGrid.current = committed.grid;
    setRows((p) => replaceGridData(p, committed.grid));
    return true;
  };
  const onStaffCommit = (score: Score) => {
    checkpoint();
    commitScore(score);
  };
  const onDraft = (score: Score) => {
    checkpoint();
    if (commitScore(score)) setScoreView(true);
    setDraftOpen(false);
  };
  const removeScore = () => {
    checkpoint();
    playback.stop();
    setTrack(NO_SCORE);
    setScoreView(false);
  };
  const toggleView = (staff: boolean) => {
    if (staff === scoreViewRef.current || trackRef.current.score === null) return;
    if (staff) {
      commitScore(trackRef.current.score);
      setSelection(null);
      setActiveRow(-1);
    } else playback.stop();
    setScoreView(staff);
  };

  // Focus the active row's input: the caret goes where a split/join/insert/delete asked
  // (`caret` is a fresh object per structural edit), otherwise to the end of the text.
  useEffect(() => {
    if (activeRow < 0) return;
    const id = requestAnimationFrame(() => {
      const input = inputRefs.current.get(activeRow);
      if (!input) return;
      input.focus();
      const offset = caret && caret.row === activeRow ? Math.min(caret.offset, input.value.length) : input.value.length;
      input.setSelectionRange(offset, offset);
    });
    return () => cancelAnimationFrame(id);
  }, [activeRow, caret]);

  // Debounced API syllabification, keyed on the text so a merged result does not
  // re-trigger it; arranged rows are never replaced (see mergeSyllabified).
  useEffect(() => {
    if (debounceTimer.current) clearTimeout(debounceTimer.current);
    if (!joinedText.trim() || !needsSyllabify(rowsRef.current)) return;
    debounceTimer.current = setTimeout(async () => {
      try {
        const res = await nlpApi.syllabify(joinedText);
        setRows((prev) => mergeSyllabified(prev, res.data as GridData));
      } catch (error) {
        // Every row already carries a local estimate; the API result would only refine it.
        console.warn('syllabify request failed; keeping local estimates', { snippetId, error });
      }
    }, SYLLABIFY_DEBOUNCE_MS);
    return () => {
      if (debounceTimer.current) clearTimeout(debounceTimer.current);
    };
  }, [joinedText, snippetId]);

  /** The content to save: text, grid and type, plus the score (explicit null after Remove score). */
  const contentBody = useCallback((): SnippetUpdateBody => {
    const current = rowsRef.current;
    const body: SnippetUpdateBody = {
      raw_text: rawTextForSave(current),
      grid_data: current.gridData,
      snippet_type: snippetTypeRef.current,
    };
    const score = trackRef.current.score;
    if (score !== null) {
      body.score = score;
      body.score_view = scoreViewRef.current;
    } else if (useCanvasStore.getState().snippets.get(snippetId)?.score != null) {
      body.score = null;
    }
    return body;
  }, [snippetId]);

  // Save & close (a score the server would refuse keeps the editor open with a notice)
  const save = useCallback(async () => {
    if (isSaving.current) return;
    isSaving.current = true;
    let close = true;
    try {
      await updateSnippet(snippetId, contentBody());
    } catch (error) {
      if (!(error instanceof ScoreSaveError)) throw error;
      console.warn('score editor: save refused', { snippetId, reason: error.invalid.reason });
      setNotice(`The score does not fit these lines (${error.invalid.reason}); fix it or remove the score.`);
      close = false;
    } finally {
      isSaving.current = false;
      if (close) closeEditor(snippetId);
    }
  }, [snippetId, updateSnippet, closeEditor, contentBody]);

  // Voice capture: save pending edits without closing, and take the rows of a server-appended snippet.
  useEffect(
    () =>
      registerEditorBridge(snippetId, {
        flush: async () => {
          await updateSnippet(snippetId, contentBody());
        },
        reload: (next) => {
          const nextRows = initEditorState(next.raw_text, next.grid_data);
          const nextTrack = initTrack(next, nextRows.gridData);
          trackedGrid.current = nextRows.gridData;
          setRows(nextRows);
          setTrack(nextTrack);
          setScoreView(next.score_view === true && nextTrack.score !== null);
          setSelection(null);
          setSnippetType(next.snippet_type);
        },
      }),
    [snippetId, updateSnippet, contentBody, setTrack, setScoreView],
  );

  // Click-outside (the record buttons and the recording modal keep the editor open)
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      const target = e.target instanceof Element ? e.target : null;
      if (target?.closest('[data-keep-editor-open]') || keepsOpenRef.current(target)) return;
      if (editorRef.current && !editorRef.current.contains(e.target as Node)) {
        save();
      }
    };
    const id = setTimeout(() => document.addEventListener('mousedown', handler), 100);
    return () => {
      clearTimeout(id);
      document.removeEventListener('mousedown', handler);
    };
  }, [save]);

  // ---- Row and chunk operations ----

  const updateLine = (row: number, value: string) => {
    setRows((prev) => typeLine(prev, row, value));
    setSelection((sel) => (sel && sel.row === row ? null : sel));
  };

  const selectCell = (row: number, col: number, extend: boolean) => {
    // Shift-click on another row selects whole rows (for "Rhymes in these lines").
    if (extend && rhymeMap.shiftClick(row, selection?.row ?? null)) {
      setSelection(null);
      editorRef.current?.focus();
      return;
    }
    rhymeMap.clearSpan();
    setSelection((sel) => {
      if (extend && sel && sel.row === row) {
        return { row, start: Math.min(sel.start, col), end: Math.max(sel.end, col + 1) };
      }
      return { row, start: col, end: col + 1 };
    });
    editorRef.current?.focus();
  };

  const moveChunk = (row: number, start: number, end: number, to: number) => {
    const line = gridLineForRow(rowsRef.current, row);
    if (!line) return;
    const len = end - start;
    const landing = Math.min(Math.max(to, 0), line.cells.length - len);
    checkpoint();
    setRows((prev) => moveChunkInRow(prev, row, start, end, to));
    setSelection({ row, start: landing, end: landing + len });
  };

  /** Arrow nudge; right at the end of the line inserts a rest before the selection (see nudgeSelection). */
  const nudgeChunk = (sel: CellSelection, direction: -1 | 1) => {
    const next = nudgeSelection(rowsRef.current, sel, direction);
    if (next.state === rowsRef.current) return;
    checkpoint();
    setRows(next.state);
    setSelection(next.selection);
  };

  const insertRestBefore = (sel: CellSelection) => {
    checkpoint();
    setRows((prev) => insertRestInRow(prev, sel.row, sel.start));
    setSelection({ row: sel.row, start: sel.start + 1, end: sel.end + 1 });
  };

  const removeSelectedRests = (sel: CellSelection) => {
    const line = gridLineForRow(rowsRef.current, sel.row);
    if (!line || !line.cells.slice(sel.start, sel.end).every((c) => c.rest)) return;
    checkpoint();
    setRows((prev) => removeCellsInRow(prev, sel.row, sel.start, sel.end));
    setSelection(null);
  };

  const moveRow = (row: number, direction: -1 | 1) => {
    const to = row + direction;
    if (to < 0 || to >= rowsRef.current.lines.length) return;
    checkpoint();
    setRows((prev) => reorderRows(prev, row, to));
    setSelection((sel) => (sel && sel.row === row ? { ...sel, row: to } : sel && sel.row === to ? { ...sel, row } : sel));
  };

  const activateRow = (row: number) => {
    setSelection(null);
    rhymeMap.clearSpan();
    setActiveRow(row);
  };

  // ---- Keyboard ----

  /** Enter / Backspace / Delete that change the row structure (see `rowKeyAction`). */
  const applyRowKey = (e: ReactKeyboardEvent<HTMLInputElement>, row: number): boolean => {
    const input = e.currentTarget;
    const action = rowKeyAction({
      key: e.key,
      text: input.value,
      selectionStart: input.selectionStart ?? input.value.length,
      selectionEnd: input.selectionEnd ?? input.value.length,
      row,
      rowCount: lines.length,
      composing: e.nativeEvent.isComposing,
    });
    if (action.kind === 'none') return false;
    e.preventDefault();
    setSelection(null);
    checkpoint();
    setRows((prev) => {
      switch (action.kind) {
        case 'split': {
          const typed = action.text === prev.lines[row] ? prev : typeLine(prev, row, action.text);
          return splitRow(typed, row, action.caret);
        }
        case 'joinPrevious':
          return joinWithPrevious(prev, row);
        case 'joinNext':
          return joinWithNext(prev, row);
        case 'deleteEmpty':
          return deleteRow(prev, row);
      }
    });
    return true;
  };

  /** Ctrl/Cmd+Shift+B and the context menu: add the selected text of a row input to the word bank. */
  const addSelectionToBank = (selected: string) => {
    // Rest marks are not part of words: "go_now" adds "go now".
    const text = displayText(selected);
    if (text.trim() === '') return;
    void useWordBankStore.getState().addFromText(text, 'editor');
  };

  /** Ctrl/Cmd+Shift+M (or Alt+Shift+M) and the menu: map the selection's whole lines. */
  const openRhymeMap = (sel: MapSelection) => {
    const problem = rhymeMap.openFrom(sel);
    if (problem !== null) setNotice(problem);
  };

  const onInputKeyDown = (e: ReactKeyboardEvent<HTMLInputElement>, row: number) => {
    if (isRhymeMapShortcut(e.nativeEvent)) {
      // The caret's line counts: a partial selection maps the whole line.
      e.preventDefault();
      openRhymeMap({ kind: 'text', row });
      return;
    }
    if (isAddSelectionShortcut(e.nativeEvent)) {
      const text = selectedFieldText(e.currentTarget.value, e.currentTarget.selectionStart, e.currentTarget.selectionEnd);
      if (text.trim() !== '') {
        e.preventDefault();
        addSelectionToBank(text);
      }
      return;
    }
    if (applyRowKey(e, row)) return;
    switch (e.key) {
      case 'Tab': {
        e.preventDefault();
        if (e.shiftKey) {
          if (row > 0) setActiveRow(row - 1);
        } else if (row === lines.length - 1) {
          setRows((prev) => insertRow(prev, row));
        } else {
          setActiveRow(row + 1);
        }
        break;
      }
      case 'Escape': {
        e.preventDefault();
        setActiveRow(-1);
        break;
      }
      case 'ArrowUp': {
        if (e.altKey) {
          e.preventDefault();
          moveRow(row, -1);
        } else if (row > 0) {
          e.preventDefault();
          setActiveRow(row - 1);
        }
        break;
      }
      case 'ArrowDown': {
        if (e.altKey) {
          e.preventDefault();
          moveRow(row, 1);
        } else if (row < lines.length - 1) {
          e.preventDefault();
          setActiveRow(row + 1);
        }
        break;
      }
    }
  };

  const onEditorKeyDown = (e: ReactKeyboardEvent) => {
    if (isTextTarget(e.target)) return;
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && (e.key === 'z' || e.key === 'Z' || e.key === 'y')) {
      // The editor's own history (grid, staff and score together); the canvas undo waits until it closes.
      e.preventDefault();
      e.stopPropagation();
      if (e.key === 'y' || e.shiftKey) redoLocal();
      else undoLocal();
      return;
    }
    const mapSelection: MapSelection | null = rhymeMap.rowSpan
      ? { kind: 'rows', ...rhymeMap.rowSpan }
      : selection
        ? { kind: 'cells', row: selection.row }
        : null;
    if (isRhymeMapShortcut(e.nativeEvent)) {
      e.preventDefault();
      if (mapSelection !== null) openRhymeMap(mapSelection);
      return;
    }
    if (e.key === 'Escape') {
      e.preventDefault();
      if (selection) setSelection(null);
      else if (rhymeMap.rowSpan) rhymeMap.clearSpan();
      else if (rhymeMap.escape()) return;
      else if (activeRow >= 0) setActiveRow(-1);
      else save();
      return;
    }
    if (!selection) return;
    switch (e.key) {
      case 'Insert':
      case '+':
        e.preventDefault();
        insertRestBefore(selection);
        break;
      case 'Delete':
      case 'Backspace':
      case '-':
        e.preventDefault();
        removeSelectedRests(selection);
        break;
      case 'ArrowLeft':
        e.preventDefault();
        nudgeChunk(selection, -1);
        break;
      case 'ArrowRight':
        e.preventDefault();
        nudgeChunk(selection, 1);
        break;
      case 'ArrowUp':
        if (e.altKey) {
          e.preventDefault();
          moveRow(selection.row, -1);
        }
        break;
      case 'ArrowDown':
        if (e.altKey) {
          e.preventDefault();
          moveRow(selection.row, 1);
        }
        break;
    }
  };

  if (!snippet) return null;
  let s = 1;
  let frame: CSSProperties = { position: 'relative', width: '100%', boxSizing: 'border-box' };
  if (placement.kind === 'canvas') {
    const { viewport, containerRef } = placement;
    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect) return null;
    s = viewport.zoom * snippetScale;
    frame = {
      position: 'fixed',
      left: (snippet.position_x + viewport.x) * viewport.zoom + rect.left,
      top: (snippet.position_y + viewport.y) * viewport.zoom + rect.top,
      zIndex: 1000,
    };
  }
  const color = SNIPPET_TYPE_COLORS[snippetType] || '#6b7280';

  const rowLines = lines.map((_, row) => gridLineForRow(rows, row));
  const cellCountPerRow = rowLines.map((line, row) => (line ? line.cells.length : 0) + (row === activeRow ? 1 : 0));
  const maxCells = Math.max(...cellCountPerRow, 4);
  const contentWidth = (maxCells * CELL_WIDTH + PADDING * 2 + COUNT_COLUMN_WIDTH + ROW_CONTROLS_WIDTH) * s;
  const staffShown = scoreView && track.score !== null;
  const staffWidth = (EDITOR_STAFF.rowWidth + PADDING * 2 + 16) * s;
  const sizing: CSSProperties =
    placement.kind === 'canvas'
      ? { width: Math.max(staffShown ? staffWidth : contentWidth, snippet.width * s), overflow: 'hidden' }
      : { overflowX: 'auto' };

  return (
    <div
      ref={editorRef}
      tabIndex={-1}
      onKeyDown={onEditorKeyDown}
      onClick={(e) => e.stopPropagation()}
      onDoubleClick={(e) => e.stopPropagation()}
      style={{
        ...frame,
        ...sizing,
        background: '#1c1c38',
        border: '2px solid #6366f1',
        borderRadius: 8,
        outline: 'none',
      }}
    >
      {/* Header */}
      <div
        style={{
          height: HEADER_HEIGHT * s,
          background: color,
          display: 'flex',
          alignItems: 'center',
          padding: `0 ${PADDING * s}px`,
        }}
      >
        <select
          value={snippetType}
          onChange={(e) => setSnippetType(e.target.value as SnippetType)}
          style={{
            background: 'rgba(0,0,0,0.3)',
            color: '#fff',
            border: '1px solid rgba(255,255,255,0.3)',
            borderRadius: 4,
            padding: '2px 6px',
            fontSize: 11 * s,
            fontWeight: 'bold',
            cursor: 'pointer',
            outline: 'none',
          }}
        >
          <option value="verse">VERSE</option>
          <option value="chorus">CHORUS</option>
          <option value="bridge">BRIDGE</option>
          <option value="hook">HOOK</option>
          <option value="freestyle">FREESTYLE</option>
        </select>
        {/* Musical mode: Grid / Staff view of the score, or Make score */}
        <span role="group" aria-label="View" style={{ marginLeft: 8 * s, display: 'inline-flex', gap: 2 * s }}>
          {track.score !== null ? (
            (['grid', 'staff'] as const).map((view) => {
              const active = (view === 'staff') === staffShown;
              return (
                <button
                  key={view}
                  type="button"
                  aria-pressed={active}
                  onClick={() => toggleView(view === 'staff')}
                  style={{
                    background: active ? 'rgba(255,255,255,0.25)' : 'rgba(0,0,0,0.3)',
                    color: '#fff',
                    border: '1px solid rgba(255,255,255,0.3)',
                    borderRadius: 4,
                    padding: '1px 6px',
                    fontSize: 10 * s,
                    cursor: 'pointer',
                  }}
                >
                  {view === 'grid' ? 'Grid' : 'Staff'}
                </button>
              );
            })
          ) : (
            <button
              type="button"
              data-keep-editor-open
              onClick={() => setDraftOpen(true)}
              title="Place the syllables on a rhythm staff"
              style={{
                background: 'rgba(0,0,0,0.3)',
                color: '#fff',
                border: '1px solid rgba(255,255,255,0.3)',
                borderRadius: 4,
                padding: '1px 6px',
                fontSize: 10 * s,
                cursor: 'pointer',
              }}
            >
              Make score…
            </button>
          )}
        </span>
        <span style={{ flex: 1 }} />
        {/* Score export (MIDI / MusicXML of the saved score); hidden without a score */}
        <span style={{ marginRight: 4 }}>
          <ScoreExportMenu
            snippet={{ id: snippet.id, score: track.score }}
            beforeExport={() => updateSnippet(snippetId, contentBody())}
            buttonStyle={{
              background: 'rgba(0,0,0,0.3)',
              color: '#fff',
              border: '1px solid rgba(255,255,255,0.3)',
              borderRadius: 4,
              padding: '1px 6px',
              fontSize: 10 * s,
              cursor: 'pointer',
            }}
          />
        </span>
        <RecordButton
          variant="editor"
          style={{
            background: 'rgba(0,0,0,0.3)',
            color: '#fff',
            border: '1px solid rgba(255,255,255,0.3)',
            borderRadius: 4,
            padding: '1px 6px',
            fontSize: 10 * s,
            cursor: 'pointer',
          }}
        />
      </div>

      {/* Also on: the other canvases showing this same snippet (saving first, then opening one) */}
      {canvasId !== null && otherCanvases(snippet, canvasId).length > 0 && (
        <div
          style={{
            padding: `${2 * s}px ${PADDING * s}px`,
            fontSize: 10 * s,
            color: '#a0a0c0',
            background: 'rgba(99, 102, 241, 0.08)',
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
          }}
          title="Edits to the text, type and grid show on every canvas; position and size are per canvas"
          aria-label={alsoOnText(snippet, canvasId) ?? undefined}
        >
          Also on:{' '}
          {otherCanvases(snippet, canvasId).map((c, i) => (
            <span key={c.id}>
              {i > 0 && ', '}
              <button
                type="button"
                onClick={async () => {
                  await save();
                  navigate(`/canvas/${c.id}`);
                }}
                style={{ background: 'none', border: 'none', padding: 0, color: '#c7d2fe', cursor: 'pointer', fontSize: 10 * s, textDecoration: 'underline' }}
              >
                {c.title}
              </button>
            </span>
          ))}
        </div>
      )}

      {notice !== null && (
        <div role="status" style={{ padding: `${3 * s}px ${PADDING * s}px`, fontSize: 10 * s, color: '#fca5a5', background: 'rgba(248,113,113,0.08)' }}>
          {notice}
        </div>
      )}

      <RhymeMapStrip snippetId={snippetId} scale={s} />

      {/* Staff body (musical mode) */}
      {staffShown && track.score !== null && (
        <div style={{ padding: `${PADDING * s}px` }}>
          <StaffEditor score={track.score} grid={rows.gridData} scale={s} playback={playback} onCommit={onStaffCommit} onRemoveScore={removeScore} />
        </div>
      )}

      {/* Grid body (inline: wide enough for the longest row, scrolls sideways inside the row) */}
      <div
        onContextMenu={(e) => {
          // A cell chunk or a row span: the selection menu with "Rhymes in these lines".
          if (isTextTarget(e.target)) return;
          const map: MapSelection | null = rhymeMap.rowSpan ? { kind: 'rows', ...rhymeMap.rowSpan } : selection ? { kind: 'cells', row: selection.row } : null;
          if (map === null) return;
          e.preventDefault();
          setSelectionMenu({ x: e.clientX, y: e.clientY, text: null, map });
        }}
        style={{
          padding: `${PADDING * s}px`,
          ...(placement.kind === 'inline' ? { minWidth: contentWidth, boxSizing: 'border-box' } : {}),
          ...(staffShown ? { display: 'none' } : {}),
        }}
      >
        {lines.map((lineText, row) => {
          const gridLine = rowLines[row];
          const isActive = row === activeRow;
          const rowSelection = selection && selection.row === row ? { start: selection.start, end: selection.end } : null;
          const strip = gridLine ? (
            <GridRow
              cells={gridLine.cells}
              count={gridLine.syllable_count}
              scale={s}
              active={isActive}
              selection={rowSelection}
              canMoveUp={row > 0}
              canMoveDown={row < lines.length - 1}
              onSelectCell={(col, extend) => selectCell(row, col, extend)}
              onActivate={() => activateRow(row)}
              onMoveChunk={(start, end, to) => moveChunk(row, start, end, to)}
              onMoveRow={(direction) => moveRow(row, direction)}
              onInsertRest={() => rowSelection && insertRestBefore({ row, ...rowSelection })}
              onRemoveRests={() => rowSelection && removeSelectedRests({ row, ...rowSelection })}
              paint={rhymeMap.paintFor(row)}
            />
          ) : (
            <GridRow
              cells={[]}
              count={0}
              scale={s}
              active={isActive}
              selection={null}
              canMoveUp={row > 0}
              canMoveDown={row < lines.length - 1}
              onSelectCell={() => undefined}
              onActivate={() => activateRow(row)}
              onMoveChunk={() => undefined}
              onMoveRow={(direction) => moveRow(row, direction)}
              onInsertRest={() => undefined}
              onRemoveRests={() => undefined}
            />
          );

          if (isActive) {
            return (
              <div key={row}>
                {strip}
                <div style={{ height: CELL_HEIGHT * s, display: 'flex', alignItems: 'center' }}>
                  <input
                    ref={(el) => {
                      if (el) inputRefs.current.set(row, el);
                      else inputRefs.current.delete(row);
                    }}
                    type="text"
                    value={lineText}
                    onChange={(e) => updateLine(row, e.target.value)}
                    onKeyDown={(e) => onInputKeyDown(e, row)}
                    onContextMenu={(e) => {
                      const input = e.currentTarget;
                      const text = selectedFieldText(input.value, input.selectionStart, input.selectionEnd);
                      // No selection: keep the browser's own menu.
                      if (text.trim() === '') return;
                      e.preventDefault();
                      setSelectionMenu({ x: e.clientX, y: e.clientY, text, map: { kind: 'text', row } });
                    }}
                    placeholder="Type lyrics..."
                    style={{
                      width: '100%',
                      height: '100%',
                      background: 'rgba(99, 102, 241, 0.08)',
                      border: '1px solid rgba(99, 102, 241, 0.25)',
                      borderRadius: 3,
                      color: '#9090b8',
                      fontFamily: 'monospace',
                      fontSize: 11 * s,
                      padding: `0 ${4 * s}px`,
                      outline: 'none',
                      boxSizing: 'border-box',
                    }}
                  />
                </div>
              </div>
            );
          }

          return (
            <div
              key={row}
              onClick={() => activateRow(row)}
              onMouseEnter={() => setHoveredRow(row)}
              onMouseLeave={() => setHoveredRow(-1)}
              style={{
                cursor: 'text',
                background: rhymeMap.inSpan(row)
                  ? 'rgba(99, 102, 241, 0.18)'
                  : hoveredRow === row
                    ? 'rgba(99, 102, 241, 0.08)'
                    : row % 2 === 0
                      ? 'rgba(36, 36, 72, 0.5)'
                      : 'transparent',
                borderRadius: 2,
              }}
            >
              {gridLine ? (
                strip
              ) : (
                <div style={{ height: CELL_HEIGHT * s, display: 'flex', alignItems: 'center', padding: `0 ${4 * s}px` }}>
                  <span style={{ fontSize: 13 * s, fontFamily: 'monospace', color: '#3a3a5a' }}>
                    {lineText.trim() || ' '}
                  </span>
                </div>
              )}
            </div>
          );
        })}
        <div style={{ paddingTop: 4 * s, fontSize: 9 * s, fontFamily: 'monospace', color: '#4a4a6a', whiteSpace: 'nowrap' }}>
          {rhymeMap.rowSpan
            ? 'shift-click another line to change the lines · right-click or ctrl+shift+M: rhymes in these lines · esc'
            : selection
            ? 'drag or ←/→ to move (→ at the end adds a rest) · shift-click extends · +· rest · − remove rest · alt+↑/↓ move line · esc'
            : 'click a syllable to select · shift-click another line selects lines · double-click to edit text · _ is a rest · ▲▼ move line · enter splits · ⌫ at start joins'}
        </div>
      </div>

      <RecordingsSection snippetId={snippetId} scale={s} />
      {draftOpen && (
        <ScoreDraftDialog snippet={snippet} onDraft={onDraft} onClose={() => setDraftOpen(false)} draftGrid={localGridDrafter(rows.gridData)} />
      )}
      {selectionMenu !== null && (
        <EditorBankMenu
          x={selectionMenu.x}
          y={selectionMenu.y}
          items={selectionMenuItems({
            text: selectionMenu.text,
            map: rhymeMap.check(selectionMenu.map),
            addToBank: addSelectionToBank,
            openMap: rhymeMap.openRange,
          })}
          onClose={closeSelectionMenu}
        />
      )}
    </div>
  );
}
