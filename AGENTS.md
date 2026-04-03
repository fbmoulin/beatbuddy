# AGENTS (BeatBuddy Pipeline V3)

## Detalhamento e Segurança

Todos os agentes operam sob supervisão do `Orchestrator`, que realiza **Validação de Artefatos** ao final de cada estágio.

### `source_separation`
- **Extração de Onsets:** Agora sincronizada com o stem isolado.
- **Hardware:** Suporte automático a CUDA/MPS.

### `drum_transcription`
- **Singleton:** Utiliza o `MT3ModelManager` para eficiência de memória.
- **Backend:** MT3-Infer (PyTorch) como padrão.

### `midi_quantizer`
- **Humanização Adaptativa:** Alinhamento via busca binária otimizada.

### `openai_advisor`
- **Retry Policy:** Protegido contra timeouts e sobrecarga da API.
- **Smart Remap:** Sugestões baseadas na distribuição real de notas.

### `evaluator`
- **AI Critique:** Agora inclui uma análise qualitativa musical no relatório final.
