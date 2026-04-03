# AGENTS

Este documento descreve os agentes operacionais do MVP `beatbuddy`, seus contratos e como eles se encadeiam no pipeline.

## Visão geral

O projeto usa agentes determinísticos orquestrados por um `song_job.json`.
Não há roteamento conversacional entre agentes.
Cada agente:

- recebe artefatos já persistidos no diretório do job;
- produz novos artefatos em caminhos estáveis;
- grava seu resultado em `work/jobs/<job_id>/artifacts/<stage>.json`;
- escreve eventos operacionais no logger do job;
- pode ser reexecutado isoladamente via CLI.

## Logs e execução assíncrona

- O pipeline usa `asyncio` internamente no runner, no orquestrador e nos agentes.
- A CLI continua simples e síncrona, encapsulando a execução com `asyncio.run(...)`.
- Cada job grava logs estruturados em:
  - `work/jobs/<job_id>/logs/pipeline.log`
- Os logs incluem eventos de início/fim de estágio, comandos externos e tempos de execução.

Ordem padrão do pipeline:

1. `audio_ingest`
2. `source_separation`
3. `drum_transcription`
4. `midi_quantizer`
5. `drumset_mapper`
6. `structure_segmenter`
7. `openai_advisor`
8. `bb_export_assistant`
9. `evaluator`

## Orquestrador

Arquivo principal: [orchestrator.py](C:\projetos-2026\beatbuddy\src\beatbuddy\orchestrator.py)

Responsabilidades:

- criar jobs em `work/jobs/<job_id>/`;
- carregar os contratos em `configs/skills/*.yaml`;
- resolver a sequência de execução dos agentes;
- expandir automaticamente prerequisites quando um estágio tardio é solicitado;
- persistir o estado de cada estágio;
- permitir rerun por estágio.

CLI pública:

- `beatbuddy init-job <arquivo>`
- `beatbuddy run <arquivo>`
- `beatbuddy run --job-file <song_job.json>`
- `beatbuddy stage <stage> --job <id>`
- `beatbuddy evaluate --job <id>`

Confiabilidade atual:

- o orquestrador possui um grafo mínimo de prerequisites por estágio;
- `run`, `stage` e `evaluate` podem disparar reconstrução upstream quando necessário;
- a validade de cache depende dos arquivos declarados em `ArtifactRecord.output_paths`.

Manifesto de referência:

- [song_job.example.json](C:\projetos-2026\beatbuddy\configs\examples\song_job.example.json)
- [beatbuddy_reference.json](C:\projetos-2026\beatbuddy\configs\beatbuddy_reference.json)

## Agentes

### `audio_ingest`

Arquivo: [audio_ingest.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\audio_ingest.py)

Função:

- converter a entrada para `input.wav` mono, `44.1kHz`, PCM via `ffmpeg`;
- medir duração;
- tentar detectar BPM com `librosa` quando disponível;
- inferir preset inicial de drumset a partir do nome/categoria da faixa.

Entradas:

- arquivo MP3/WAV informado pelo usuário.

Saídas:

- `work/jobs/<job_id>/input.wav`
- `work/jobs/<job_id>/artifacts/source_analysis.json`

Observação:

- `source_analysis.json` faz parte do contrato de cache do estágio.

### `source_separation`

Arquivo: [source_separation.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\source_separation.py)

Função:

- isolar o stem de bateria usando `Demucs` por padrão;
- aceitar `Spleeter` como backend alternativo.

Entradas:

- `input.wav`

Saídas:

- `work/jobs/<job_id>/stems/drums.wav`

### `drum_transcription`

Arquivo: [drum_transcription.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\drum_transcription.py)

Função:

- rodar `Omnizart drum transcribe`;
- copiar o primeiro `.mid` gerado para o caminho canônico do job.

Entradas:

- `stems/drums.wav`

Saídas:

- `work/jobs/<job_id>/midi/drums_raw.mid`

### `midi_quantizer`

Arquivo: [midi_quantizer.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\midi_quantizer.py)

Função:

- quantizar o MIDI em grade `1/16`;
- converter para `MIDI Type 0`;
- forçar canal 10;
- normalizar velocity com ganho e offset;
- gerar métricas de quantização.

Entradas:

- `midi/drums_raw.mid`

Saídas:

- `work/jobs/<job_id>/midi/drums_type0_q.mid`
- `work/jobs/<job_id>/artifacts/quantization_stats.json`

Observação:

- `quantization_stats.json` faz parte do contrato de cache do estágio.

### `drumset_mapper`

Arquivo: [drumset_mapper.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\drumset_mapper.py)

Função:

- reduzir o kit ao mapeamento GM mínimo do MVP;
- preservar apenas `kick`, `snare`, `closed hat` e `open hat`.
- carregar o preset BeatBuddy sugerido a partir do job ou da referência consolidada.

Mapeamento alvo:

- `36` kick
- `38` snare
- `42` closed hi-hat
- `46` open hi-hat

Entradas:

- `midi/drums_type0_q.mid`

Saídas:

- `work/jobs/<job_id>/midi/drums_gm.mid`

### `structure_segmenter`

Arquivo: [structure_segmenter.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\structure_segmenter.py)

Função:

- analisar densidade de notas por compasso;
- detectar uma possível divisão entre `part_a` e `part_b`;
- detectar candidatos a `fill` e `transition`;
- aplicar perfis de segmentação por estilo usando a referência BeatBuddy;
- degradar graciosamente quando a confiança estrutural for baixa.

Template gerado no MVP:

- `intro`
- `part_a_main`
- `part_a_fill`
- `part_b_main`
- `part_b_transition`
- `outro`

Fallback:

- se não houver evidência suficiente para `part_b`, o agente duplica `part_a` e registra warning.

Saídas:

- `work/jobs/<job_id>/artifacts/sections_plan.json`

### `bb_export_assistant`

Arquivo: [bb_export_assistant.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\bb_export_assistant.py)

Função:

- cortar o MIDI principal em arquivos por seção;
- montar o manifesto de exportação;
- gerar checklist de operação para importação manual/semi-manual no BBMO;
- sugerir a categoria BeatBuddy de destino para importação;
- respeitar override de categoria quando o job for criado com categoria preferida/bloqueada;
- consumir recomendações do `openai_advisor` quando disponíveis.

Semântica de categoria:

- se `song_category_locked` for `true`, a categoria preferida do job vira a categoria escolhida;
- se `song_category_locked` for `false`, a categoria preferida só reordena a lista de candidatas;
- a escolha estrutural continua sendo a categoria sugerida padrão quando houver evidência suficiente.

### `openai_advisor`

Arquivo: [openai_advisor.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\openai_advisor.py)

Função:

- usar a API da OpenAI via Responses API para enriquecer metadados do job;
- sugerir gênero;
- recomendar preset de drumset;
- produzir notas de operação para o BBMO.
- restringir recomendações ao vocabulário de drumsets presente em `configs/beatbuddy_reference.json`.

Comportamento:

- se `OPENAI_API_KEY` não estiver definido, o agente é marcado como `skipped`;
- se a dependência `openai` não estiver instalada, o pipeline continua sem falhar;
- se a recomendação tiver confiança suficiente, o `bb_export_assistant` passa a usar o drumset sugerido.

Saídas:

- `work/jobs/<job_id>/artifacts/openai_arrangement.json`

Entradas:

- `midi/drums_gm.mid`
- `artifacts/sections_plan.json`

Saídas:

- `work/jobs/<job_id>/sections/*.mid`
- `work/jobs/<job_id>/export_manifest.json`
- `work/jobs/<job_id>/operator_checklist.md`

### `evaluator`

Arquivo: [evaluator.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\evaluator.py)

Função:

- consolidar as métricas dos estágios anteriores;
- verificar prontidão de exportação;
- resumir estilo detectado, categorias recomendadas e drumsets candidatos;
- produzir relatórios final JSON e Markdown.

Saídas:

- `work/jobs/<job_id>/evaluation_report.json`
- `work/jobs/<job_id>/evaluation_report.md`

## Contratos de skill

Os contratos ficam em [configs/skills](C:\projetos-2026\beatbuddy\configs\skills).
Cada arquivo `.yaml` declara:

- responsabilidade;
- entradas;
- saídas;
- erros recuperáveis;
- critérios de sucesso.

Esses contratos não dirigem decisão autônoma.
Eles funcionam como documentação executável leve para o orquestrador e para futuros agentes/substituições de backend.

## Referência BeatBuddy

Arquivo: [beatbuddy_reference.json](C:\projetos-2026\beatbuddy\configs\beatbuddy_reference.json)

Função:

- registrar taxonomias extraídas de snapshots reais do ecossistema BeatBuddy;
- concentrar categorias de músicas, nomes de drumsets e um dataset inicial de canções;
- fornecer uma fonte estável para presets padrão, testes e futuras heurísticas.

Conteúdo atual:

- categorias do snapshot `Worship Songs and Kit SD Card Ready Updated Firmware 4.3`;
- taxonomia do `BeatBuddy Default Content 2.1 - Project`;
- nomes de drumsets presentes em `DRUMSETS/config.csv`;
- um conjunto inicial de músicas de worship/pop-rock para validação do pipeline.
- presets recomendados por estilo para apoiar `audio_ingest`, `drumset_mapper` e `bb_export_assistant`.

Limite:

- este arquivo não decodifica formatos binários do BeatBuddy; ele apenas consolida índices e nomes confirmados.

## Artefatos por job

Estrutura esperada:

```text
work/jobs/<job_id>/
  song_job.json
  input.wav
  export_manifest.json
  operator_checklist.md
  evaluation_report.json
  evaluation_report.md
  artifacts/
  midi/
  sections/
  stems/
```

## Dependências externas

Obrigatórias para pipeline real:

- `ffmpeg`
- `Demucs` ou `Spleeter`
- `Omnizart`

Opcionais:

- `librosa` para análise de BPM
- `openai` para recomendações via ChatGPT API

## Lint

O projeto usa `ruff` como lint e formatter.

Comandos:

- `python -m ruff check .`
- `python -m ruff format .`

Os testes não exigem esses binários porque usam backends simulados.

## Limites do MVP

Fora de escopo nesta versão:

- writer binário de `.sng`
- automação GUI completa do BBMO
- edição direta de `user_lib.pbf`
- troca dinâmica de kit no meio da música
- transcrição de kit completo com toms/crash/ride como critério de aceite

## Regras de evolução

- manter caminhos de artefato estáveis para não quebrar o orquestrador;
- qualquer novo agente deve ter arquivo próprio em `src/beatbuddy/agents/`;
- qualquer novo agente deve ter contrato em `configs/skills/`;
- se um estágio deixar de ser idempotente, isso deve ser explicitado no contrato;
- qualquer arquivo persistido e consumido por estágios posteriores deve entrar em `ArtifactRecord.output_paths`;
- preferir novos backends como opção configurável, não como substituição silenciosa do comportamento padrão.
