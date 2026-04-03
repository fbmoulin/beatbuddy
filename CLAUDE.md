# CLAUDE.md (BeatBuddy Pipeline V3)

## Comandos

```bash
# Instalação
python -m pip install -e ".[dev]"
pip install mt3-infer librosa

# Testes e Qualidade
python -m pytest -q
python -m ruff check . --fix
python -m ruff format .

# Execução V3
beatbuddy run "audio.wav" --opb --humanize
```

## Arquitetura V3

### Pipeline Inteligente
Pipeline de 9 estágios com camadas de IA contextual.

```
audio_ingest (AI Inferred) → source_separation (Onset Sync) → drum_transcription (MT3)
                                                                        ↓
                                    evaluator (AI Critique) ← bb_export_assistant (Semantic)
```

### Abstrações de Inteligência
- **`OpenAIAdvisor`**: Central de inteligência para análise estrutural, remapeamento e crítica qualitativa.
- **`Analysis Engine`**: Detecção de onsets e extração de groove para humanização adaptativa.
- **`Store`**: Camada de persistência assíncrona robusta.

## Convenções V3

- **Sync de Onsets**: Sempre extrair onsets do stem isolado em `source_separation`.
- **Performance**: Usar algoritmos eficientes (busca binária) para manipulação de ticks MIDI.
- **Modelos**: Sincronizar sempre `models.py` ao adicionar novos campos de metadados da IA.
- **Logging**: Manter o logger do job aberto durante todo o ciclo de vida do orquestrador.
