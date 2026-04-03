# AGENTS (BeatBuddy Pipeline V2)

Este documento detalha o papel e os contratos dos agentes operacionais.

## Fluxo de Dados e Orquestração

O pipeline é linear e orquestrado por um `SongJob` central. Cada estágio lê os artefatos do estágio anterior e produz seus próprios resultados no diretório do job.

### Ordem dos Agentes
1.  `audio_ingest`
2.  `source_separation`
3.  `drum_transcription`
4.  `midi_quantizer`
5.  `drumset_mapper`
6.  `structure_segmenter`
7.  `openai_advisor` (opcional)
8.  `bb_export_assistant`
9.  `evaluator`

---

## Detalhamento dos Agentes

### `audio_ingest`
- **Função:** Padronização de áudio e validação de sanidade.
- **V2:** Adicionada detecção de silêncio via `ffmpeg volumedetect`. Aborta se o áudio for muito baixo ou tiver menos de 1s.
- **Saídas:** `input.wav`, `source_analysis.json` (BPM, estilo inferido).

### `source_separation`
- **Função:** Isolamento do stem de bateria.
- **V2:** **GPU-Aware**. Detecta automaticamente CUDA ou MPS para acelerar a separação via Demucs.
- **Saídas:** `drums.wav` no diretório de stems.

### `drum_transcription`
- **Função:** Conversão de áudio para MIDI bruto.
- **V2:** Migrado para **MT3-Infer (PyTorch)**. Suporta fallback para o Omnizart legado se configurado no job.
- **Saídas:** `drums_raw.mid`.

### `midi_quantizer`
- **Função:** Alinhamento rítmico e limpeza.
- **V2:** **Motor de Humanização**. Aplica micro-jitter de timing e variações de velocity para evitar o som robótico.
- **Saídas:** `drums_type0_q.mid`, `quantization_stats.json`.

### `structure_segmenter`
- **Função:** Análise de densidade e planejamento de seções.
- **V2:** Identifica transições críticas e marca seções com `requires_crash=True` para garantir impacto no retorno dos fills.
- **Saídas:** `sections_plan.json`.

### `bb_export_assistant`
- **Função:** Geração de assets finais para o BeatBuddy Manager.
- **V2:** Suporta **Modo One-Press (OPB)** (gera `song_opb.mid`) e injeta automaticamente a nota MIDI 49 (Crash) em seções marcadas.
- **Saídas:** `.mid` por seção, `song_opb.mid` (opcional), `export_manifest.json`, `operator_checklist.md`.

---

## Infraestrutura Compartilhada

- **`StageContext`:** Injeta o logger, runner e acesso a diretórios padronizados.
- **`calculate_file_hash`:** Função SHA-256 utilizada pelo orquestrador para garantir que o cache reflete o estado real dos arquivos de entrada.
- **Async I/O:** Todos os agentes utilizam a camada `store.py` assíncrona para maximizar a performance do loop de eventos.
