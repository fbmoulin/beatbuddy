# CLAUDE.md (BeatBuddy Pipeline V3)

## Comandos

```bash
# Qualidade e Testes
python -m pytest -q
python -m ruff check . --fix
python -m ruff format .

# Execução
beatbuddy run "audio.wav" --opb --humanize
```

## Arquitetura e Reliability

### Camadas de Segurança
- **`tenacity`**: Decoradores de retry em `OpenAIAdvisor` para tolerância a falhas de rede.
- **`Validation Engine`**: Módulo `validation.py` integrado ao orquestrador para checagem de corrupção de arquivos.
- **`MT3ModelManager`**: Singleton em `drum_transcription.py` para evitar memory leaks e redundância de carga.

### Frontend Bridge (Futuro)
- **`FastAPI`**: Exposição do orquestrador via endpoints REST e WebSockets para logs em tempo real.

## Convenções

- **Onsets**: Sempre sincronizar com o stem isolado em `source_separation`.
- **Pesos**: Usar o Singleton manager para modelos pesados de MIR.
- **Errors**: Seguir o padrão `raise ... from err`.
