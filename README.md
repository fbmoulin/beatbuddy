# BeatBuddy Pipeline V2

Pipeline CLI avançado em Python para transformar arquivos de áudio (`MP3/WAV`) em assets de bateria prontos para o ecossistema BeatBuddy, com foco em fidelidade sonora, humanização e facilidade de uso ao vivo.

Documentação complementar:

- [AGENTS.md](./AGENTS.md): arquitetura detalhada dos agentes, contratos e lógica de segmentação.
- [configs/beatbuddy_reference.json](./configs/beatbuddy_reference.json): taxonomia oficial extraída de snapshots reais do ecossistema BeatBuddy.

## Novidades da Versão V2

- **Modo One-Press (OPB):** Exportação opcional da música completa em um único arquivo MIDI, eliminando a necessidade de gerenciar partes manualmente no pedal.
- **Smart Downbeat Crash:** Injeção inteligente de prato de ataque (Crash) no início de compassos que seguem transições, garantindo continuidade rítmica.
- **Humanização de MIDI:** Motor de micro-timing jitter e variação dinâmica de velocidade (velocity) para dar vida aos grooves e evitar o som robótico.
- **Transcrição SOTA (PyTorch):** Novo backend `MT3-Infer` baseado em PyTorch, mais preciso e leve que o Omnizart legado.
- **Hardware Acceleration:** Separação de áudio (Demucs) agora detecta e utiliza automaticamente GPU (CUDA ou Apple Silicon MPS).
- **Cache Robusto por Hash:** Invalidação de cache baseada em hash SHA-256 do arquivo original, garantindo integridade total dos dados.

## O que o Pipeline faz

- Normaliza áudio de entrada e detecta silêncio via `ffmpeg`.
- Isola bateria com `Demucs` acelerado por GPU.
- Transcreve bateria para MIDI via `MT3-Infer`.
- Quantiza com humanização ajustável e converte para `MIDI Type 0`.
- Mapeia notas para o padrão BeatBuddy (incluindo Crash, Ride e Toms).
- Segmenta a estrutura da música com base em densidade rítmica e estilos.
- Gera artefatos finais: manifestos JSON, checklists de operação e relatórios de qualidade.

## Dependências externas

- `ffmpeg` (obrigatório)
- `Demucs` (via pip)
- `mt3-infer` (novo backend padrão)
- `librosa` (opcional, para análise de BPM)
- `openai` (opcional, para o advisor inteligente)

## Instalação

```bash
python -m pip install -e ".[dev]"
python -m pip install -e ".[openai]"
# Recomendado instalar o novo transcritor
pip install mt3-infer
```

## Uso

```bash
# Execução padrão (Multi-Part)
beatbuddy run "song.wav"

# Execução com One-Press (OPB) e Humanização forte
beatbuddy run "song.wav" --opb --humanize --humanize-strength 0.8

# Configuração de categoria e lock
beatbuddy run "song.wav" --preferred-song-category "English" --lock-song-category

# Comandos de manutenção
beatbuddy stage midi_quantizer --job meu-job-id
beatbuddy evaluate --job meu-job-id
```

## Estrutura de Pastas

```text
src/beatbuddy/         Código fonte (Orquestrador, Agentes, Engine MIDI)
configs/               Referências BeatBuddy e contratos de skills
tests/                 Suite de testes (Unitários e Integração E2E)
work/jobs/             Diretório de saída (artefatos, logs e cache)
```

## Desenvolvimento e Qualidade

O projeto segue rigorosos padrões de engenharia:

- **Linting:** 100% aprovado pelo `ruff`.
- **Tipagem:** Python 3.12 modern generics.
- **Async:** I/O não bloqueante e orquestração assíncrona.
- **Testes:** Cobertura de integração com mocks de hardware.

```bash
python -m pytest /mnt/c/projetos-2026/beatbuddy/tests -q
python -m ruff check .
```
