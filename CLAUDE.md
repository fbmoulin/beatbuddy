# CLAUDE.md (BeatBuddy Pipeline V2)

Guia de desenvolvimento para o BeatBuddy MVP Pipeline.

## Comandos Essenciais

```bash
# Instalação
python -m pip install -e ".[dev]"
pip install mt3-infer

# Testes
python -m pytest -q
python -m pytest tests/test_midi.py -q

# Lint e Format
python -m ruff check . --fix
python -m ruff format .

# CLI Principal
beatbuddy run "song.wav" --opb --humanize
beatbuddy init-job "song.wav" --job-id my-track
beatbuddy stage midi_quantizer --job my-track
```

## Arquitetura V2

### Modelo de Pipeline
Pipeline determinístico de 9 estágios orquestrado por dependências.

```
audio_ingest → source_separation → drum_transcription (MT3) → midi_quantizer (Humanized)
                                                                        ↓
                                    evaluator ← bb_export_assistant ← structure_segmenter
                                                        ╎
                                                  openai_advisor (optional)
```

### Abstrações Chave
- **`Orchestrator`**: Gerencia o grafo de dependências e a integridade do cache via hashing SHA-256 dos inputs.
- **`StageAgent`**: Protocolo assíncrono para agentes sem estado.
- **`Store`**: Camada de I/O assíncrona (`asyncio.to_thread`) para modelos Pydantic e JSON.
- **`MidiEngine`**: Utilitários para quantização, humanização, concatenação e injeção de notas.

### Comportamento de Cache
O cache é invalidado se:
1. O arquivo `ArtifactRecord` de um estágio não existir.
2. Qualquer arquivo em `output_paths` estiver ausente.
3. O `input_hash` (SHA-256 do arquivo original ou do output do prerequisite) não coincidir com o atual.

## Convenções de Código

- **Python 3.12+**: Uso obrigatório de `from __future__ import annotations` e genéricos modernos `func[T](...)`.
- **Async Internals**: Internos são assíncronos; CLI é síncrona via `asyncio.run()`.
- **Exceptions**: Sempre usar `raise ... from err` para manter o encadeamento de erros.
- **Ruff**: Configuração de 100 caracteres por linha, aspas duplas.
- **Tests**: Mockar sempre `mt3_infer` e `Runner` (FakeRunner) para evitar dependência de hardware em CI.

## Adicionando Novos Recursos
1. Adicionar campos ao `SongJob` em `models.py` se necessário.
2. Implementar lógica no agente ou utilitário correspondente.
3. Atualizar o `FakeRunner` ou mocks em `tests/conftest.py` se houver novas chamadas externas.
4. Validar via E2E integration test.
