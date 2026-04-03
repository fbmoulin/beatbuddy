# BeatBuddy MVP Pipeline

Pipeline CLI em Python para transformar `MP3/WAV` em artefatos de bateria prontos para o ecossistema BeatBuddy.

Documentação complementar:

- [AGENTS.md](C:\projetos-2026\beatbuddy\AGENTS.md): arquitetura dos agentes, contratos e limites do MVP.

## O que este MVP faz

- Normaliza áudio de entrada para `input.wav` canônico via `ffmpeg`.
- Isola o stem de bateria com `Demucs` ou `Spleeter`.
- Transcreve bateria para MIDI via `Omnizart`.
- Quantiza e converte para `MIDI Type 0` no canal 10.
- Aplica mapeamento GM mínimo (`36`, `38`, `42`, `46`).
- Segmenta o groove em seções BeatBuddy.
- Gera `.mid` por seção, `export_manifest.json`, checklist de operação no BBMO e relatório de avaliação.

## Dependências externas

O pacote Python não embute os backends pesados. Para um pipeline completo, instale:

- `ffmpeg`
- `Demucs` ou `Spleeter`
- `Omnizart`

## Instalação

```bash
python -m pip install -e .[dev]
```

## Uso

```bash
beatbuddy run "C:\musicas\song.wav"
beatbuddy init-job "C:\musicas\song.wav" --job-id minha-faixa
beatbuddy run --job-file "C:\projetos-2026\beatbuddy\configs\examples\song_job.example.json"
beatbuddy stage midi_quantizer --job meu-job-id
beatbuddy evaluate --job meu-job-id
```

Os jobs ficam em `work/jobs/<job_id>/`.

Fluxos suportados:

- execução direta a partir do arquivo de áudio;
- criação prévia de `song_job.json` com `init-job`;
- execução a partir de um manifesto versionado com `--job-file`.

## Estrutura

```text
AGENTS.md              visão operacional dos agentes
configs/skills/        contratos operacionais dos agentes
configs/examples/      exemplos de manifestos `song_job.json`
src/beatbuddy/         pacote principal
tests/                 testes unitários e de integração
work/jobs/<job_id>/    artefatos por execução
```

## Desenvolvimento

Rodar a suíte:

```bash
python -m pytest -q
```

Observações:

- os testes usam backends simulados para `ffmpeg`, `Demucs` e `Omnizart`;
- a pasta `work/jobs/` é criada por execução;
- o pipeline real depende de binários instalados no host.
