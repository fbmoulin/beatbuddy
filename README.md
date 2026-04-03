# BeatBuddy Pipeline V3 (SOTA 2026)

O BeatBuddy Pipeline V3 é o estado da arte na transformação de áudio em assets de bateria para o ecossistema BeatBuddy. Esta versão integra inteligência artificial generativa em todas as camadas para garantir fidelidade musical, nomenclatura intuitiva e groove humano.

Documentação complementar:

- [AGENTS.md](./AGENTS.md): Arquitetura dos agentes inteligentes e lógica de onsets.
- [configs/beatbuddy_reference.json](./configs/beatbuddy_reference.json): Taxonomia BeatBuddy.

## Inovações da Versão V3

- **Inteligência Semântica Musical:** Identificação automática de seções (Verse, Chorus, Bridge) via OpenAI, com renomeação inteligente de arquivos MIDI.
- **Humanização Adaptativa (Groove Extraction):** Extração de micro-timing real a partir dos ataques (onsets) do áudio original, preservando o "feeling" do baterista.
- **Mapeamento Contextual (Smart Remap):** Re-mapeamento MIDI inteligente baseado na análise de distribuição de notas e gênero musical via IA.
- **Enriquecimento Prévio (Ingest AI):** Predição de estilo e drumset baseada no nome do arquivo e metadados antes do processamento.
- **AI Musical Critique:** Avaliação qualitativa final do MIDI gerado por um "produtor musical virtual" no relatório de avaliação.

## Funcionalidades Core (V2 Legacy + V3)

- **Modo One-Press (OPB):** Exportação da música completa em um único MIDI.
- **Smart Downbeat Crash:** Injeção automática de pratos em transições.
- **Hardware Acceleration:** Separação Demucs acelerada por GPU (CUDA/MPS).
- **Transcrição MT3:** Backend PyTorch de alta precisão.
- **Async I/O:** Performance otimizada com hashing SHA-256 para cache.

## Instalação

```bash
python -m pip install -e ".[dev]"
pip install mt3-infer librosa torch
```

## Uso

```bash
# Execução V3 Full (Semântica + Groove + OPB)
beatbuddy run "Back_In_Black.mp3" --opb --humanize --humanize-strength 0.7
```

## Qualidade e Engenharia

- **Performance:** Busca binária para alinhamento de onsets ($O(\log N)$).
- **Sincronia:** Extração de onsets diretamente do stem de bateria isolado.
- **Padrões:** Python 3.12, Ruff, Pytest E2E.
