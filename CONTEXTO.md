# CONTEXTO — SOI

Estado atual do projeto, para o Claude e para quem for mexer no código. Curto e atualizado; regras de
trabalho no CLAUDE.md, instruções para usuários no README.

## Objetivo
STM32 como "osciloscópio com funções extras" para técnicas fototérmicas e fotoacústicas de baixo custo
(fotoacústica, lente/espelho térmico, efeito miragem, z-scan, luminescência resolvida no tempo) com lasers de
diodo baratos, sem lock-in nem chopper comerciais. Meta: sistema pequeno e portátil.

## Hardware
- WeAct Black Pill STM32F401CCU6 (cristal 25 MHz), USB-C CDC (VID 0483 / PID 5740). A placa do Ideapad identificou
  DEV_ID 0x431 (STM32F411xC): tratar como F401/F411 e conferir cada placa em Configurações → STM32 (fw ≥ 2.7.1).
- Ventoinha Intel 4 fios (chopper mecânico, 7 pás): PWM 25 kHz em PA2 via 330 Ω, tacômetro em PA1 com pull-up 10 kΩ a
  3,3 V (nunca a 12 V), 12 V próprio com GND comum; ligar o STM32 antes dos 12 V. Figura: docs/images/system_wiring_*.
  Pull-down 5 kΩ e capacitor no PA8→laser ainda NÃO instalados (02/12); laser com PWM que não desliga em diagnóstico.
- OPT101 → PA0 (ADC, 0–3,3 V). Saída de ~7,5 mV a Vs − 1,3 V: com Vs = 3,3 V, máx. ~2,0 V.
- INMP441 (I2S): SCK PB13, WS PB12, SD PB15.
- Modulação do laser: PWM em PA8 (via driver); sincronismo em PB0. Laser 532 nm.
- **PA8 → entrada TTL/PWM de módulos de laser baratos: SEMPRE resistor em série** (24/11 dois drivers queimaram com
  ligação direta, 12 V). O módulo tem pull-up interno (TTL solto = 3,88 V) e injeta ~2 Vpp de ruído. Montagem que
  funciona: 1 kΩ em série + pull-down 5 kΩ, terra comum; capacitor 1–10 nF sugerido. Ligar o STM32 antes dos 12 V.
  Registrado em docs/02.
- Célula fotoacústica "Camara" V2 (desenhos de 04/12 e 07/12): bloco 21 × 23,3 × 16 mm, câmara Ø5 × 16 mm (~314 mm³),
  canal Ø1 × 8 mm até o microfone (V1: ~3 mm) e 8 mm até o furo de equalização (fechado nas medidas), janela de
  lâmina de 1 mm. Ressonância do ramo canal + volume do microfone estimada em 5,5–6,5 kHz (não medida).
  Desde 23/11 sem a câmara do microfone e com nova fixação do INMP441 (acabou o vazamento da baixa frequência).
  Estado baixo em 19/11 (célula antiga): f0 = 1052 Hz, Q ≈ 4,2.
- Células: **V1** (sem o-ring, vedação por folha de silicone, canal câmara→microfone ~3 mm); a **V2** (acima) está em
  uso e é a única do artigo. Medidas e calibração mestre Inox+latão (03/12), até a manhã de 09/12, ficam em
  `interface/Medidas/celula_V1/` (README lá) e valem só para a V1; a V2 precisa de calibração nova. A interface só lista
  `CAL_*` de `interface/Medidas/` (sem subpastas). Calibração V2: Inox×latão de 10/12 11:15 (2–2485,7 Hz). Cabeçalho grava só
  `# Celula = Camara`; sem campo de versão (V1/V2), decisão do Marcos (09/12). Medidas da V2 vão em `interface/Medidas/` (a primeira: DUPLO de 09/12 14:00).
- Modo OPC na V2 (16/12): célula virada para baixo, espelho sem uso, lâmina de silicone no furo de baixo (melhor que
  O-ring um pouco maior que os 5 mm), folha por cima apertada por lâmina de vidro; funciona bem (Al papel n ≈ 1,40 em duas montagens). Em docs/07.
- Peças de Al (todas termicamente grossas): disco "pequena" ~12–15 × ~5 mm (~2 g, medir exato), 30×20×18 mm
  (~29 g) e 120×20×18 mm (~117 g).
- A ventoinha do laser gera 170,2 Hz + harmônicos (340, 510, 681, 851, 1021 Hz; f0 varia 169,6–171,8 Hz), que
  chegam ao INMP441 também pela bancada.
- 2º SOI montado (em uso desde 24/11); o 1º foi para teste de um amigo.
- PC do lab (fica com o SOI, lança as medidas): "Ideapad" (i3-6100U, Windows 10 até 06/12, Ubuntu desde então), tela
  1366×768. Desenvolvimento e trabalho pesado no Ryzen (padrão). Mesma pasta nos dois, `/srv/claude/Dropbox/SOI`,
  sincronizada pelo Dropbox (código só pelo git); venv em `~/.venvs/soi`, abrir com `./rodar_interface.sh`; medidas
  antigas do Windows em Drive `Claude/SOI_transferencias`.
- Arquivos (regra de 09/12): por padrão tudo vai para `/srv/claude/Dropbox`; Drive só a pedido do Marcos. Vídeos de divulgação em `/srv/claude/Dropbox/SOI_divulgacao`.
- Chopper: disco de 84 mm, anéis de 2/10/50 furos, em `hardware/chopper_disc/chopper_disc_84.*`.
- Microfone: sistema aguardando INMP441 novos (o último morreu após ressolda em 07/12; ICS-43434 do breakout tem SEL–LRCL em curto). Conferir PB12 (WS) ao montar.

## Estrutura
- `firmware/` — STM32Cube (HAL + USB Device da ST em `src/usb`), PlatformIO com `framework = stm32cube`.
  OPT101 bruto a 200 kS/s com o estado do laser no bit 15; INMP441 a 48 kHz. Binário em `binarios/`.
- `interface/soi_controller.py` — PySide6/PyQt + pyqtgraph, lock-in em software, modo simulado. É o arquivo que se
  roda (janela principal, main()); código dividido em soi_const/analise/dsp/serial/sim/widgets/headless + soi_win_*
  (métodos da janela por assunto).
  `interface/soi_i18n.py` — idioma (pt/en pelo Windows, `SOI_LANG` força) e tabela pt→en.
  `soi_serie.py` (aba Medidas em Série), `soi_ruido.py` (detectar ruídos de fundo), `soi_layout.py` (2.5.0:
  painel lateral com seções recolhíveis, ajuste à tela). `docs/tests/check_window_size.py` confere 1366×768 a 125 %.
- `rodar_interface.bat`, `varredura.bat`, `campanha_deriva.bat` — atalhos (miniconda).
- Pasta local (`/srv/claude/Dropbox/SOI`, Ideapad e Ryzen) é um clone git e se atualiza só por git (checkout da
  branch em teste ou `git pull`), sem cópias de arquivos. Medidas e dados ficam fora do git.
- `docs/01..08` (inglês; 07 = calibração, 08 = exemplos com medidas reais), `examples/` (CSVs + script das
  figuras), `docs/tests/`, `packaging/` + `.github/workflows` (executável nas Releases).

## Versões
- PR #16 (17/12, aguarda mesclar): interface 2.23.2, firmware 2.7.1. 2.23.1/2.23.2: leitura da serial em lotes de 5 ms e espera de
  2 ms no processo leitor (CPU do processo principal no Ideapad 109 % → 70 %, filho da serial 66 % → 8 %, zero perdas); a pasta do
  Ideapad já roda a 2.23.2. `main` até a 2.23.0 (PR #15, 16/12). Antes, `main` (PR #14, 16/12): interface 2.22.3, firmware 2.7.1. 2.21.0: convenção de fase 2 (Δφ igual com laser e chopper,
  independente do OSR, chave `# Convencao_fase`); 2.22.0: atraso do sistema no fim da varredura e aviso acima de 6 µs
  da calibração; 2.22.3: aviso de sinal fraco do OPT101 na varredura do chopper (2.22.1/2.22.2 revertidas). Release
  v2.20.2 publicada em 10/12 (tag `v*` na main gera o executável e a release sozinha); 2.22.3 ainda sem tag. Releases
  antigas: v1.0.0, v2.3.0. Modos de modulação (Laser PWM / Chopper / Externo), calibração da
  faixa da ventoinha, timeout por ponto (20 s), perdas USB por ponto no CSV, ruído com séries harmônicas, comando I0,
  PID da ventoinha, `estabilidade_chopper.py`, disco de chopper (`hardware/chopper_disc/`), figura de conexões.
- Release 2.5.1 (27/11, firmware 2.0.0 intacto): branch `claude/project-thread-8d8oy5` (inclui a 2.5.0: janela para
  1366×768, simulado automático, remoções; e a 2.5.1: varreduras da aba OPT101/INMP441 no padrão do Modo Duplo,
  warm-up 600 s, Configurações enxuta). PR para main; tag v2.5.1 e executável Windows só depois do OK do Marcos.
- Versões de firmware e interface são independentes (ver CLAUDE.md).

## Descobertas principais (detalhes em NOTAS_MEDIDAS.md)
- Dados até 23/11 não confiáveis (arquivados). Com a célula nova a baixa frequência mede bem.
- Campanha noturna 26–27/11 (48/48 medidas): 1 repetição basta; warm-up de 120 s basta para o S normalizado
  (Modo Duplo), mas 600 s por sensor isolado (OPT101 leva 600–1200 s); τ adaptativo = precisão do fixo em metade do
  tempo; PWM a partir de 40 %; o limite é a deriva entre horas → referência no mesmo bloco de tempo; zerar filtros
  funciona nas varreduras embaralhadas.
- Deriva de S ao ligar o laser: aquecimento local sob o feixe. Evitar múltiplos de 60 Hz e a série da ventoinha (170,2 Hz).
- SNR do ponto: verde ≥ 25 dB (erro ≲ 10 %), amarelo 15–25, vermelho < 15 dB.
- Calibração por duas amostras (Al + Inox, sempre a mesma face); conferir f0 da célula antes de aplicar.
  Trocar a amostra altera o alinhamento: não comparar intensidades entre amostras, só forma e fase.
- Chopper com Inox (02/12): fundo da ventoinha (laser bloqueado só para a célula) = 26–34 % do sinal no INMP441, muito
  reprodutível (~3 %), fase ~oposta (|S| subestimado 26–34 %, Δφ quase igual). Medir o bloqueado no mesmo bloco e
  subtrair vetorialmente; testar distância/isolamento da ventoinha.
- Célula V2 (10/12): chopper anel de 50 = laser direto em forma de S (~1 %) até 2,49 kHz; acima de 3 kHz 74 % dos
  pontos têm a rotação mudando na média (S ainda ≤ 4,5 %). Fase do chopper adiantada 59 µs em relação ao laser: era a
  convenção de fase da interface, dependente do OSR (FASE_CHOPPER.md); corrigida na 2.21.0, arquivos antigos convertidos
  ao abrir. Sobra uma constante de −7 a +2° entre chopper e laser (geometria do feixe). R_OPT101 muda ×2,7 entre
  varreduras: só forma e fase. Artigo passou para os dados V2 (V1 em
  Artigo/dados/celula_V1_20261203). Relatório em Medidas/analise_celula_V2_20261210.

## Planos próximos
- Chopper: cooler de 4 fios + disco com anéis de 2/4/8/16 furos; malha fechada de 1000 a 5800 rpm (07/12); pás
  detectadas pelo OPT101 + tacômetro (2.12.0). Interface 2.13–2.15: duas fases + tabela rpm→duty, proteção do disco
  PVC, troca de anel mantém a rpm. Controle do chopper fica na interface (decisão do Marcos, 09/12), sem mudar o firmware.
- Obter medidas experimentais válidas nos próximos dias para um artigo (Marcos pedirá ajuda com dados e gráficos).
- Laptop do lab (Windows 10, 1366×768): validar a 2.5.1. Medir o trimpot de ganho do OPT101 (500k // 1M interno).
- PCB do SOI em standby.

## Pendências / ideias
- Scripts de bancada de 16/12 (`chopper_headless.py`, `bateria_*.sh`, varreduras, linearidade, ruído/Allan, `rodar_interface.sh`) na raiz do repo; wrapper provisório do modo sem janela (futuras versões: opções de chopper na linha de comando, motor de passo para bloquear o feixe).
- LEMBRETE: medida de 24 h do ruído acústico (fundo com PWM 0, Sinal x t em ~10, 30 e 100 Hz) para ver a
  variação com o horário (aulas, rodovia).
- Segundo INMP441 de referência fora da célula (L/R no mesmo I2S): subtração no PC com H calibrado ou LMS;
  calibrar com chirp numa caixa de som em várias posições. Verificar banda USB para 2 canais a 48 kHz.
- Célula diferencial (tipo Miklós) para cancelar ruído ambiente — ideia futura.
- Subtração do fundo do ventilador no modo óptico (feixe bloqueado); firmware opcional com entrada TTL no bit 14.
- Itens ⚠ em docs/01 e docs/02: driver do laser, alimentação do OPT101, descrição da célula.
- Entrada limitada a 0–3,3 V (avaliar condicionamento de sinal).
- Aba HP 34401A (RS-232/SCPI) — ideia, não iniciada.
- Lâmpada flash Hamamatsu L9456-01 (trigger pelo STM32), pulsos lidos pelo OPT101 a ~200 kS/s.
- Abandonadas em 27/11 (a célula nova melhorou muito o sistema): sensor NTC na câmara, célula com espaçador,
  célula de volume mínimo, modelo de duas camadas, correção de deriva entre blocos.
- Aguardam OK / firmware 2.1.0 (junto com o chopper): desligamento automático do laser.
- Próxima atualização do firmware (avaliar, decisão do Marcos 07/12): controle do chopper na placa (anti-windup no
  PID + tabela rpm→duty, hoje feitos pela interface 2.13.0) e leitura dos dois canais do I2S.
- Separar ruído da sala × vibração por coerência entre dois INMP441 (Marcos testará).
- Esta interface é a referência de estilo para QuadPV e TipGas.
