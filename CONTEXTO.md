# CONTEXTO — SOI

Estado atual (22/12/2026), para o Claude e para quem for mexer no código. Regras de trabalho no CLAUDE.md; medidas em
NOTAS_MEDIDAS.md; o que saiu daqui está no histórico do git.

## Objetivo
STM32 como "osciloscópio com funções extras" para técnicas fototérmicas e fotoacústicas com lasers de diodo baratos,
sem lock-in nem chopper comerciais; sistema pequeno e portátil.

## Artigo (`Artigo/`, fora do git)
- v1 submetida ao arXiv (pacote de 18/12; fontes em `Artigo/versao_arxiv_v1_20261218/`). Depois, Photoacoustics.
- 21/12: revisão em `Artigo/REVISAO_artigo_20261221.md`. Partes A, B e D aplicadas (entram na v2
  do arXiv; pacote ainda não montado). Em aberto: parte C e B4 (calor lateral, conferir Chow e Quimby no texto completo).
- Falta para a revista: composição dos filmes, potência e diâmetro do feixe na amostra, dados públicos, declarações da
  Elsevier; repetir o Ti em OPC com a folha colada (uma só montagem até agora).

## Hardware
- Black Pill STM32F401 (cristal 25 MHz), USB-C CDC. A placa do Ideapad é F411 (DEV_ID 0x431): tratar como F401/F411 e
  conferir em Configurações → STM32. Dois SOI montados.
- OPT101 → PA0 (0–3,3 V; com Vs = 3,3 V a saída máx. é ~2,0 V). INMP441 (I2S): SCK PB13, WS PB12, SD PB15.
- Laser 532 nm: PWM em PA8 só via driver; sincronismo em PB0. Módulo de laser barato: 1 kΩ em série + pull-down 5 kΩ
  (docs/02, CLAUDE.md); pull-down e capacitor ainda NÃO instalados (02/12).
- Ventoinha Intel 4 fios (chopper, 7 pás): PWM 25 kHz em PA2 via 330 Ω, tacômetro em PA1 com pull-up 10 kΩ a 3,3 V,
  12 V próprio com GND comum, ligar o STM32 antes. Disco de 84 mm (2/10/50 furos): `hardware/chopper_disc/`.
  A ventoinha do laser gera 170,2 Hz + harmônicos (evitar na grade de frequências).
- Célula **V2** "Camara" (única do artigo): câmara Ø5 × 16 mm, canal Ø1 × 8 mm até o microfone, janela de lâmina de
  1 mm, vedação com silicone. Calibração: Inox × latão de 10/12 11:15. Cabeçalho grava só `# Celula = Camara`.
  Medidas V1 ficam em `interface/Medidas/celula_V1/` (valem só para a V1); a interface lista só `CAL_*` de
  `interface/Medidas/` (sem subpastas). Modo OPC na V2 em docs/07. Célula "Nakaura": em projeto (memória do projeto).
- Peças de Al (termicamente grossas): disco ~12–15 × ~5 mm, 30×20×18 mm (~29 g), 120×20×18 mm (~117 g).
- Microfone: aguardando INMP441 novos (o último morreu após ressolda em 07/12; no breakout ICS-43434 SEL–LRCL está em
  curto). Conferir PB12 (WS) ao montar.
- PCs: Ryzen (padrão) e Ideapad (lab, Ubuntu, 1366×768). Pasta `/srv/claude/Dropbox/SOI` nos dois, clone git (código só
  pelo git), venv `~/.venvs/soi`, abrir com `./rodar_interface.sh`. Tudo mais em `/srv/claude/Dropbox`; Drive só a
  pedido; divulgação em `/srv/claude/Dropbox/divulgacao/SOI_divulgacao`.

## Estrutura
- `firmware/`: STM32Cube (HAL + USB Device), PlatformIO. OPT101 a 200 kS/s com o estado do laser no bit 15; INMP441 a
  48 kHz. Binário em `binarios/`.
- `interface/soi_controller.py` (PySide6/PyQt + pyqtgraph, lock-in em software, modo simulado) é o arquivo que se roda;
  módulos `soi_const/analise/dsp/serial/sim/widgets/headless/serie/ruido/layout/i18n/lente` e `soi_win_*`; `tlfit_models.py` é
  cópia dos modelos do TMTL2.
  `docs/tests/check_window_size.py` confere 1366×768 a 125 %.
- `docs/01..08` (07 = calibração, 08 = exemplos), `examples/`, `packaging/` + `.github/workflows` (executável nas Releases).
- Scripts de bancada de 16/12 (`chopper_headless.py`, `bateria_*.sh`, varreduras, linearidade, ruído/Allan) na raiz.

## Versões
- Release v2.23.2 (PR #16): interface 2.23.2, firmware 2.7.1 (tag `v*` na main gera o executável e a release).
- 2.24.0 (22/12; interface só, firmware 2.7.1), testada só no modo simulado, sem a placa:
  - Aba **Lente Térmica** (OPT101, sem microfone): dois feixes ou feixe único, modelos Shen e TL+TL-Fluid do TMTL2 somando os
    pulsos anteriores. No feixe único, medir sempre a referência sem a amostra: a queda do laser no pulso erra D (até 40 %
    com queda de 0,5 % e t_c parecido com o tempo de aquecimento do laser, na simulação).
  - A aba Modo Duplo passou a se chamar **Fotoacústica**; arquivos, colunas e cabeçalhos seguem com `DUPLO`/`Modo Duplo`.
  - Avisos em etiquetas curtas em todas as abas, com o texto completo no balão.
- 2.23.3 (21/12): correção do "Salvar de novo" depois de repetições, interface mais leve. Documentação reescrita.
- Marcos de 2.21–2.23: convenção de fase 2 (2.21.0, `# Convencao_fase`), atraso do sistema e aviso acima de 6 µs
  (2.22.0), leitura da serial em lotes de 5 ms (2.23.x).

## Descobertas principais (detalhes em NOTAS_MEDIDAS.md)
- 1 repetição basta; warm-up 120 s para S normalizado (aba Fotoacústica), 600 s por sensor isolado; τ adaptativo; o limite é a
  deriva entre horas → referência no mesmo bloco de tempo. Evitar múltiplos de 60 Hz e 170,2 Hz.
- SNR do ponto: verde ≥ 40 dB, amarelo 30–40, vermelho < 30 dB.
- Calibração por duas amostras (inox × latão, mesma face); trocar a amostra altera o alinhamento: comparar só forma e fase.
- Chopper (V2, 10/12): igual ao laser direto até 2,49 kHz; fundo da ventoinha 26–34 % do sinal (medir bloqueado e
  subtrair). R_OPT101 muda ×2,7 entre varreduras: só forma e fase.

## Pendências / ideias
- **Testar com a placa a fase do OPT101 em frequências redondas** (pedido do Marcos, 21/12): rodar `teste_fase_opt101.py` no
  IdeaPad (~3 min, interface fechada). O resultado decide se a correção da borda do laser entra na interface.
  Script em `/srv/claude/Dropbox/SOI_teste_fase/`; mede em 1000 e 1206,4 Hz, com e sem a correção.
- **Lente térmica com a placa** (2027): conferir a aba com amostra real; no feixe único, medir antes o pulso do laser sem amostra
  (~90 Hz, PWM 100 %) para saber quanto a potência varia.
- Filmes sobre Inox/Ni (proposta de 21/12, sem aprovação do Marcos ainda): `interface/Medidas/metodologia_filmes_20261221/RELATORIO.md`
  (razão com a mesma peça nua, 100 Hz–3,8 kHz, massa do filme em balança, 2 montagens, um filme de 8–12 µm). Os k e d do
  Ni+filme de 16/12 supunham interface zero.
- Planejado: firmware com controle do chopper na placa e leitura dos dois canais do I2S (controle hoje na interface).
- Segundo INMP441 de referência (subtração/coerência), célula diferencial tipo Miklós.
- Subtração do fundo do ventilador no modo óptico; medir o trimpot de ganho do OPT101; PCB em standby.
- Medida de 24 h do ruído acústico (PWM 0; ~10, 30 e 100 Hz); aba HP 34401A; lâmpada flash Hamamatsu L9456-01.
- Itens ⚠ em docs/01 e docs/02 (driver do laser, alimentação do OPT101, descrição da célula).
