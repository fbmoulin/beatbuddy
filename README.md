# BeatBuddy MVP Pipeline

Pipeline CLI em Python para transformar `MP3/WAV` em artefatos de bateria prontos para o ecossistema BeatBuddy.

Documentação complementar:

- [AGENTS.md](C:\projetos-2026\beatbuddy\AGENTS.md): arquitetura dos agentes, contratos e limites do MVP.
- [configs/beatbuddy_reference.json](C:\projetos-2026\beatbuddy\configs\beatbuddy_reference.json): taxonomia extraída de snapshots reais do ecossistema BeatBuddy no Google Drive.

## O que este MVP faz

- Normaliza áudio de entrada para `input.wav` canônico via `ffmpeg`.
- Isola o stem de bateria com `Demucs` ou `Spleeter`.
- Transcreve bateria para MIDI via `Omnizart`.
- Quantiza e converte para `MIDI Type 0` no canal 10.
- Aplica mapeamento GM mínimo (`36`, `38`, `42`, `46`).
- Usa a referência versionada do BeatBuddy para alinhar presets reais de drumset.
- Segmenta o groove em seções BeatBuddy.
- Ajusta a segmentação com perfis por estilo derivados da taxonomia BeatBuddy.
- Usa a API da OpenAI opcionalmente para sugerir gênero, drumset e notas de operação.
- Restringe recomendações da OpenAI aos drumsets reais presentes na referência BeatBuddy versionada.
- Gera `.mid` por seção, `export_manifest.json`, checklist de operação no BBMO e relatório de avaliação.
- Sugere a categoria BeatBuddy de importação com base no perfil estrutural detectado.
- Executa o pipeline sobre uma base `asyncio`, mantendo a CLI síncrona para uso simples.
- Gera logs estruturados por job em `work/jobs/<job_id>/logs/pipeline.log`.
- Resolve automaticamente dependências de estágios quando você pede um estágio tardio.
- Considera sidecars JSON obrigatórios como parte da validade do cache dos produtores.

## Dependências externas

O pacote Python não embute os backends pesados. Para um pipeline completo, instale:

- `ffmpeg`
- `Demucs` ou `Spleeter`
- `Omnizart`
- `openai` se quiser habilitar o estágio `openai_advisor`

## Instalação

```bash
python -m pip install -e .[dev]
python -m pip install -e .[openai]
```

## Uso

```bash
beatbuddy run "C:\musicas\song.wav"
beatbuddy run "C:\musicas\song.wav" --openai-model gpt-5-mini
beatbuddy run "C:\musicas\song.wav" --preferred-song-category "English" --lock-song-category
beatbuddy init-job "C:\musicas\song.wav" --job-id minha-faixa
beatbuddy init-job "C:\musicas\song.wav" --preferred-song-category "Ballad-mini"
beatbuddy run --job-file "C:\projetos-2026\beatbuddy\configs\examples\song_job.example.json"
beatbuddy stage midi_quantizer --job meu-job-id
beatbuddy evaluate --job meu-job-id
```

Os jobs ficam em `work/jobs/<job_id>/`.

Fluxos suportados:

- execução direta a partir do arquivo de áudio;
- criação prévia de `song_job.json` com `init-job`;
- execução a partir de um manifesto versionado com `--job-file`.
- execução de estágio isolado com resolução automática de prerequisites.

Para habilitar a integração com a API da OpenAI:

```bash
set OPENAI_API_KEY=sua-chave
beatbuddy run "C:\musicas\song.wav" --openai-model gpt-5-mini
```

## Estrutura

```text
AGENTS.md              visão operacional dos agentes
configs/skills/        contratos operacionais dos agentes
configs/examples/      exemplos de manifestos `song_job.json`
configs/beatbuddy_reference.json
                       taxonomia de categorias, drumsets e dataset inicial
src/beatbuddy/         pacote principal
tests/                 testes unitários e de integração
work/jobs/<job_id>/    artefatos por execução
```

## Desenvolvimento

Rodar a suíte:

```bash
python -m pytest -q
python -m ruff check .
python -m ruff format .
```

Observações:

- os testes usam backends simulados para `ffmpeg`, `Demucs` e `Omnizart`;
- a pasta `work/jobs/` é criada por execução;
- o arquivo de log por job fica em `work/jobs/<job_id>/logs/pipeline.log`;
- a implementação interna do orquestrador e dos agentes é assíncrona;
- `configs/beatbuddy_reference.json` pode alimentar presets iniciais do `drumset_mapper` e a curadoria de faixas de validação;
- o `structure_segmenter` e o `evaluator` reaproveitam essa referência para taxonomia, perfis e relatórios;
- presets explícitos do usuário podem ser preservados com `drumset_locked`;
- a categoria BeatBuddy também pode ser fixada no job com `preferred_song_category` e `song_category_locked`;
- sem lock, `preferred_song_category` atua como dica forte e reordena candidatas, mas não substitui automaticamente a escolha estrutural;
- `audio_ingest` e `midi_quantizer` agora incluem seus sidecars persistidos na validade de cache;
- o pipeline real depende de binários instalados no host.
