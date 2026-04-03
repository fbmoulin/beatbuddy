# AGENTS (BeatBuddy Pipeline V3)

## Detalhamento dos Agentes Inteligentes

### `audio_ingest`
- **V3:** Agora usa a IA para analisar o **nome do arquivo** e prever o estilo/drumset antes do processamento.
- Realiza normalização e detecção de silêncio rigorosa.

### `source_separation`
- **V3:** Além da separação por GPU, agora é responsável pela **Extração de Onsets**.
- Ao extrair onsets do stem de bateria isolado, garantimos sincronia perfeita para a humanização.

### `drumset_mapper`
- **V3:** Implementa o **Smart Remap**.
- Analisa a distribuição de notas e consulta a IA para corrigir possíveis erros de mapeamento do transcritor baseados no gênero musical.

### `midi_quantizer`
- **V3:** Implementa **Humanização Adaptativa**.
- Usa busca binária para alinhar cada nota MIDI ao ataque (onset) original mais próximo, capturando o pocket real do baterista.

### `bb_export_assistant`
- **V3:** Implementa **Rotulagem Semântica**.
- Renomeia arquivos MIDI fisicamente (ex: `verse.mid`) e enriquece o checklist do operador com nomes musicais reais.

### `evaluator`
- **V3:** Inclui o **AI Musical Critique**.
- Fornece um feedback textual qualitativo sobre a musicalidade do MIDI gerado.
