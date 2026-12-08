"""Character boundaries from the local llama.cpp model's token pieces."""

import codecs
import json
from http.client import HTTPConnection, HTTPException

from pydantic import BaseModel

from doc_grounded_rag.generate.llm_client import ProviderError


class _Token(BaseModel):
    piece: str | list[int]


class _Tokens(BaseModel):
    tokens: list[_Token]


def token_offsets(text: str, port: int) -> list[tuple[int, int]]:
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(
            "POST",
            "/tokenize",
            json.dumps(
                dict(
                    content=text,
                    with_pieces=True,
                    add_special=False,
                    parse_special=False,
                )
            ),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ProviderError(f"Local tokenizer returned HTTP {response.status}.")
        tokens = _Tokens.model_validate_json(response.read()).tokens
        # A UTF-8 character can cross token boundaries. Cutting there must
        # retain only complete source characters.
        decoder = codecs.getincrementaldecoder("utf-8")()
        start = 0
        offsets = []
        for token in tokens:
            piece = token.piece
            raw = piece.encode() if isinstance(piece, str) else bytes(piece)
            decoded = decoder.decode(raw)
            if not text.startswith(decoded, start):
                raise ValueError("Token pieces differ from source")
            end = start + len(decoded)
            offsets.append((start, end))
            start = end
        decoder.decode(b"", final=True)
        if start != len(text):
            raise ValueError("Token pieces omitted source text")
        return offsets
    except (OSError, HTTPException, ValueError) as exc:
        raise ProviderError(
            f"Check the local llama-server tokenizer on port {port}: {exc}"
        ) from exc
    finally:
        connection.close()
