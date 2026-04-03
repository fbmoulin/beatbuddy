# AGENTS (BeatBuddy Pipeline V3)

## Detalhamento e Orquestração Web

Os agentes agora podem ser monitorados em tempo real via interface Web.

### Integração com API
O `Orchestrator` é envolto pela FastAPI, que traduz o progresso dos agentes em estados visíveis na dashboard:
- **`pending`**: Cinza / Baixa opacidade.
- **`running`**: Amber pulsante + logs ativos.
- **`success`**: Neon Blue + metadados disponíveis.
- **`failed`**: Red + erro detalhado.

### Segurança de Dados
O módulo `validation.py` garante que os arquivos gerados pelos agentes e servidos pela API (`/artifacts`) são íntegros e prontos para uso no BeatBuddy Manager.
