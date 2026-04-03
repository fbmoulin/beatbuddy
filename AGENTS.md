# AGENTS

Este documento descreve os agentes operacionais do MVP `beatbuddy`, seus contratos e como eles se encadeiam no pipeline.

## Visão geral

O projeto usa agentes determinísticos orquestrados por um `song_job.json`.
Não há roteamento conversacional entre agentes.
Cada agente:

- recebe artefatos já persistidos no diretório do job;
- produz novos artefatos em caminhos estáveis;
- grava seu resultado em `work/jobs/<job_id>/artifacts/<stage>.json`;
- pode ser reexecutado isoladamente via CLI.

Ordem padrão do pipeline:

1. `audio_ingest`
2. `source_separation`
3. `drum_transcription`
4. `midi_quantizer`
5. `drumset_mapper`
6. `structure_segmenter`
7. `bb_export_assistant`
8. `evaluator`

## Orquestrador

Arquivo principal: [orchestrator.py](C:\projetos-2026\beatbuddy\src\beatbuddy\orchestrator.py)

Responsabilidades:

- criar jobs em `work/jobs/<job_id>/`;
- carregar os contratos em `configs/skills/*.yaml`;
- resolver a sequência de execução dos agentes;
- persistir o estado de cada estágio;
- permitir rerun por estágio.

CLI pública:

- `beatbuddy init-job <arquivo>`
- `beatbuddy run <arquivo>`
- `beatbuddy run --job-file <song_job.json>`
- `beatbuddy stage <stage> --job <id>`
- `beatbuddy evaluate --job <id>`

Manifesto de referência:

- [song_job.example.json](C:\projetos-2026\beatbuddy\configs\examples\song_job.example.json)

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

### `drumset_mapper`

Arquivo: [drumset_mapper.py](C:\projetos-2026\beatbuddy\src\beatbuddy\agents\drumset_mapper.py)

Função:

- reduzir o kit ao mapeamento GM mínimo do MVP;
- preservar apenas `kick`, `snare`, `closed hat` e `open hat`.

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
- gerar checklist de operação para importação manual/semi-manual no BBMO.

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
- preferir novos backends como opção configurável, não como substituição silenciosa do comportamento padrão.
