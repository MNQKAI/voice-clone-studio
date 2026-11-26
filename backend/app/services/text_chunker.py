"""Text Normalization & Sentence Chunking Service.

Prepares raw input text for neural zero-shot TTS inference by:
1. Sanitizing quotes, expanding common abbreviations, and standardizing whitespace.
2. Segmenting text by sentence and clause boundaries.
3. Grouping sentences into natural prosodic chunks (<= 200 chars target, <= 220 chars hard limit).
4. Ensuring consistent terminal punctuation for optimal TTS flow-matching acoustics.
"""

from typing import List
import re
import logging

logger = logging.getLogger(__name__)

# Target prosody chunk length and hard limit
TARGET_MAX_CHARS = 200
HARD_LIMIT_CHARS = 220

# Abbreviation expansion map to prevent erroneous splits and improve pronunciation
ABBREVIATIONS = [
    (r"\bMr\.", "Mister"),
    (r"\bMrs\.", "Mistress"),
    (r"\bMs\.", "Miss"),
    (r"\bDr\.", "Doctor"),
    (r"\bProf\.", "Professor"),
    (r"\bvs\.", "versus"),
    (r"\betc\.", "etcetera"),
    (r"\be\.g\.", "for example"),
    (r"\bi\.e\.", "that is"),
    (r"\bSr\.", "Senior"),
    (r"\bJr\.", "Junior"),
    (r"\bSt\.", "Saint"),
    (r"\bdept\.", "department"),
    (r"\bapprox\.", "approximately"),
    (r"\s+&\s+", " and "),
]


class TextChunker:
    """Sanitizes text and splits into boundary-aware, length-bounded chunks for TTS."""

    def __init__(
        self,
        max_chars: int = TARGET_MAX_CHARS,
        hard_limit: int = HARD_LIMIT_CHARS,
        clause_threshold: int = 75,
    ):
        self.max_chars = max_chars
        self.hard_limit = hard_limit
        self.clause_threshold = clause_threshold

    def sanitize(self, text: str) -> str:
        """Sanitize text: clean quotes, expand abbreviations, and normalize whitespace."""
        if not text:
            return ""

        # 1. Clean smart quotes & typographical symbols
        text = text.replace("“", '"').replace("”", '"')
        text = text.replace("‘", "'").replace("’", "'")
        text = text.replace("…", "...")
        text = text.replace("–", "—")  # en-dash to em-dash

        # 2. Normalize whitespace and newlines
        text = re.sub(r"\r\n|\r", "\n", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s+", "\n", text)

        # 3. Expand common abbreviations
        for pattern, replacement in ABBREVIATIONS:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

        return text.strip()

    @staticmethod
    def _ensure_terminal_punctuation(chunk: str) -> str:
        """Ensure chunk ends with terminal punctuation ('.', '!', '?')."""
        chunk = chunk.strip()
        if not chunk:
            return ""

        if chunk[-1] in (".", "!", "?"):
            return chunk

        if chunk[-1] in (",", ";", ":", "-", "—"):
            return chunk[:-1].strip() + "."

        return chunk + "."

    def _split_long_clause(self, clause: str, limit: int) -> List[str]:
        """Split a long clause into word-bounded pieces strictly <= limit."""
        words = clause.split()
        pieces: List[str] = []
        current: List[str] = []
        current_len = 0

        for w in words:
            word_len = len(w)
            add_len = word_len + (1 if current else 0)
            if current_len + add_len <= limit:
                current.append(w)
                current_len += add_len
            else:
                if current:
                    pieces.append(" ".join(current))
                current = [w]
                current_len = word_len

        if current:
            pieces.append(" ".join(current))

        return pieces

    def _split_sentence_into_subunits(self, sentence: str) -> List[str]:
        """Split a single sentence exceeding max_chars or clause threshold at clause boundaries."""
        # Split on commas, semicolons, colons, em-dashes, and spaced hyphens
        clause_pattern = r"(?<=,)\s+|(?<=;)\s+|(?<=:)\s+|(?<=[—])\s*|\s+-\s+"
        raw_clauses = [c.strip() for c in re.split(clause_pattern, sentence) if c.strip()]

        if not raw_clauses:
            raw_clauses = [sentence]

        subunits: List[str] = []
        for clause in raw_clauses:
            # Capitalize first character if lowercase to trigger acoustic pitch reset at clause onset
            if clause and clause[0].islower():
                clause = clause[0].upper() + clause[1:]

            if len(clause) <= self.hard_limit:
                subunits.append(clause)
            else:
                subunits.extend(self._split_long_clause(clause, self.hard_limit - 5))

        return subunits

    def chunk_text(self, text: str) -> List[str]:
        """Split text into clean, punctuated chunks suitable for TTS inference.

        Args:
            text: Raw input text.

        Returns:
            List of clean text chunks, each <= hard_limit characters.
        """
        sanitized = self.sanitize(text)
        if not sanitized:
            return []

        # 1. Split on sentence boundaries (. ! ? ; \n)
        sentence_pattern = r"(?<=[.!?;\n])\s+"
        raw_sentences = [s.strip() for s in re.split(sentence_pattern, sanitized) if s.strip()]

        # 2. Decompose sentences into clause subunits if they exceed clause_threshold or max_chars
        units: List[str] = []
        for s in raw_sentences:
            has_clause_break = bool(re.search(r"[,;:\u2014]|\s+-\s+", s))
            if (len(s) >= self.clause_threshold and has_clause_break) or len(s) > self.max_chars:
                units.extend(self._split_sentence_into_subunits(s))
            else:
                units.append(s)

        # 3. Group consecutive units up to max_chars (avoid packing distinct clauses)
        raw_chunks: List[str] = []
        current_chunk = ""

        for unit in units:
            if not current_chunk:
                current_chunk = unit
            else:
                # Only combine extremely short fragments (< 30 chars) to prevent rushed pacing
                if len(current_chunk) < 30 and (len(current_chunk) + len(unit) + 1 <= self.max_chars):
                    current_chunk = f"{current_chunk} {unit}"
                else:
                    raw_chunks.append(current_chunk)
                    current_chunk = unit

        if current_chunk:
            raw_chunks.append(current_chunk)

        # 4. Final pass: apply terminal punctuation and enforce hard limit
        final_chunks: List[str] = []
        for rc in raw_chunks:
            chunk = self._ensure_terminal_punctuation(rc)
            if len(chunk) <= self.hard_limit:
                final_chunks.append(chunk)
            else:
                # If adding punctuation or boundary pushed it over hard_limit, split further
                pieces = self._split_long_clause(rc, self.hard_limit - 5)
                for p in pieces:
                    final_chunks.append(self._ensure_terminal_punctuation(p))

        logger.debug("Segmented text into %d chunks.", len(final_chunks))
        return final_chunks
