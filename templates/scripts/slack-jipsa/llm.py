"""Claude API 1회 호출 — 요약·품목 분류·캡처 판독·위키 정리용(도구·세션 없음).

키는 데몬이 slack-jipsa.env 의 ANTHROPIC_API_KEY 로 init() 한다. 실패는 예외로 올려
호출부가 로그를 남기고 None/'' 처리(알림 작업은 30분 재시도)하게 둔다.
"""
from __future__ import annotations

import base64
import mimetypes
from datetime import datetime, timedelta, timezone
from pathlib import Path

import anthropic

MODELS = {'haiku': 'claude-haiku-5-5', 'sonnet': 'claude-sonnet-5-5', 'opus': 'claude-opus-5-5'}
_client: anthropic.Anthropic | None = None


def init(api_key: str) -> None:
    global _client
    # SDK 가 429·5xx·연결 오류를 지수 백오프로 재시도한다.
    _client = anthropic.Anthropic(api_key=api_key, timeout=300, max_retries=3)


def ask(prompt: str, model: str = 'sonnet', system: str = '', images=(),
        effort: str = 'medium', max_tokens: int = 16000) -> str:
    """프롬프트(+이미지 파일 경로들) → 답 텍스트. model 은 별칭(sonnet 등) 또는 전체 ID."""
    if _client is None:
        raise RuntimeError('ANTHROPIC_API_KEY 없음 — slack-jipsa.env 에 넣어주세요')
    content = [{'type': 'image', 'source': {
        'type': 'base64',
        'media_type': mimetypes.guess_type(str(p))[0] or 'image/png',
        'data': base64.standard_b64encode(Path(p).read_bytes()).decode('ascii')}}
        for p in images]
    content.append({'type': 'text', 'text': prompt})
    # API 는 오늘 날짜를 모른다(CLI 는 자동 주입) → 기한·연도 추정이 틀리지 않게 KST 날짜를 준다.
    now = datetime.now(timezone(timedelta(hours=9)))
    today = f"오늘은 {now:%Y-%m-%d}({'월화수목금토일'[now.weekday()]}) {now:%H:%M} KST 입니다."
    r = _client.messages.create(
        model=MODELS.get(model, model), max_tokens=max_tokens,
        output_config={'effort': effort},
        system=today + ('\n\n' + system if system else ''),
        messages=[{'role': 'user', 'content': content}])
    if r.stop_reason != 'end_turn':      # max_tokens 잘림·refusal 은 반쪽 결과 대신 실패로
        raise RuntimeError(f'stop_reason={r.stop_reason} ({r._request_id})')
    return ''.join(b.text for b in r.content if b.type == 'text').strip()
