# BeatBuddy Pipeline V3 (SOTA 2026)

O BeatBuddy Pipeline V3 é o estado da arte na transformação de áudio em assets de bateria para o ecossistema BeatBuddy. Esta versão integra inteligência artificial generativa em todas as camadas e uma infraestrutura de missão crítica para garantir fidelidade musical e confiabilidade total.

Documentação complementar:

- [AGENTS.md](./AGENTS.md): Arquitetura dos agentes inteligentes, lógica de onsets e validação.
- [CLAUDE.md](./CLAUDE.md): Guia de desenvolvimento e arquitetura técnica.
- [conductor/beatbuddy-frontend-plan.md](./conductor/beatbuddy-frontend-plan.md): Plano para a interface High-Tech.

## Inovações e Confiabilidade

- **Inteligência Semântica Musical:** Identificação automática de seções (Verse, Chorus, Bridge) via OpenAI.
- **Humanização Adaptativa:** Extração de micro-timing real a partir do áudio original.
- **Robustez de API:** Política de Retry com exponential backoff para todas as integrações de IA.
- **Validação de Artefatos:** Sanity checks automáticos para MIDI e JSON logo após a geração.
- **Performance SOTA:** Busca binária para alinhamento ($O(\log N)$) e Model Singleton para economia de memória.

## Próximos Passos: High-Tech UI

Estamos expandindo o pipeline CLI para uma interface web moderna (Next.js 15 + FastAPI) com estética "Cyber-Tactical", oferecendo visualização de ondas em tempo real e mapas de pipeline interativos.

## Instalação e Uso

```bash
python -m pip install -e ".[dev]"
pip install mt3-infer librosa torch tenacity
beatbuddy run "audio.mp3" --opb --humanize
```

## Qualidade

- **Linting:** 100% aprovado pelo `ruff`.
- **Testes:** Suite completa de integração e testes unitários de onsets.
