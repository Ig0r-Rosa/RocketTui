<div align="center">

# 🚀 RocketTui

### O launcher de jogos em pixel art que faz seu terminal parecer uma vitrine retrô.

**Steam + atalhos customizados + jogos + apps + comandos + TUI** — tudo em uma interface rápida, bonita e feita para viver no terminal.

![RocketTui preview](assets/exemplo.png)

</div>

---

## Por que o RocketTui existe?

Porque abrir jogo não precisa ser sem graça.

O **RocketTui** nasceu da ideia de misturar três coisas que combinam demais:

- a velocidade de uma **TUI**
- o charme de **pixel art truecolor**
- a praticidade de um launcher que entende **Steam e comando customizado**

O resultado é um launcher leve, direto e com personalidade: você navega por cards, vê capas em pixel art, favorita seus jogos e abre tudo sem sair do fluxo do terminal.

## Destaques

- 🎮 **Launcher para Steam e não-Steam** — AppID, caminho de executável ou comando livre.
- 🧩 **Comando é comando** — rode jogo, script, TUI, app, wrapper (`mangohud %command%`) ou o que fizer sentido no seu setup.
- 🖼️ **Pixel art de verdade no terminal** — renderização truecolor com estilo retrô.
- 🎲 **500 capas aleatórias prontas** — artes convertidas de jogos populares (pixel art) para quando você não quiser escolher imagem manualmente.
- ⚡ **Leve e sem dependência obrigatória** — Python 3 + stdlib.
- 🧭 **Navegação rápida** — busca, ordenação, favoritos, modal de criação/edição e preview visual.
- 🐧 **Nascido para Linux/TTY** — ótimo para setups minimalistas (e funciona muito bem em terminal comum também).

## Filosofia

O RocketTui segue uma ideia simples:

> **Seu launcher deve ser rápido, hackeável e bonito — sem virar um monstro de configurações.**

- **Terminal-first**: abrir e jogar em segundos.
- **Pixel art com identidade**: interface com clima de arcade.
- **Você manda no comando**: Steam, executável, script, gamescope, wrapper, TUI… o launcher não te prende.
- **Sem sobrecarga**: código simples, fácil de entender e fácil de adaptar.

## Preview

A imagem acima (`assets/exemplo.png`) mostra o visual atual do RocketTui com cards, detalhes do jogo e a navegação em estilo arcade.

## Instalação

### Requisitos

- Python 3.10+ (recomendado)
- Terminal com suporte a cores ANSI/truecolor (para melhor experiência)
- Linux (principal alvo; funciona bem em ambientes Unix-like)

### Instalar (comando `rockettui`)

```bash
git clone <seu-repo>
cd TuiGameLauncher
./install.sh
```

Depois disso, abra com:

```bash
rockettui
```

> Se o comando não for encontrado, adicione `~/.local/bin` ao PATH:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Instalar com atalho no menu de aplicativos

```bash
./install.sh --desktop
```

Isso instala o comando **e** cria um atalho no menu de apps com ícone de foguete em pixel art.

### Desinstalar

```bash
rockettui --uninstall
```

Remove o app/comando e o atalho desktop (se existir), **preservando** config/dados.

### Desinstalar completamente

```bash
rockettui --uninstall-full
```

Remove tudo: app, atalho, config, cache e dados locais do RocketTui.

## Como usar

```bash
rockettui
```

### Atalhos principais

| Tecla | Ação |
|---|---|
| `↑ ↓ ← →` / `hjkl` | Navegar pelos cards |
| `Enter` | Iniciar jogo selecionado |
| `/` ou digitar | Buscar |
| `c` | Limpar busca |
| `a` | Adicionar jogo |
| `e` | Editar jogo |
| `d` | Remover jogo |
| `Ctrl+S` | Salvar (criação/edição) |
| `Ctrl+R` | Trocar para uma arte/wallpaper aleatória (criação/edição) |
| `f` | Favoritar/desfavoritar |
| `s` | Alternar ordenação |
| `i` | Mostrar/ocultar painel de detalhes |
| `?` | Ajuda |
| `q` | Sair |

## Como cadastrar jogos

No modal de **adicionar/editar**, você pode preencher:

- **AppID Steam** (ex.: `413150`)
- **Caminho** (executável/script)
- **Comando** (comando livre)

> Regra: preencha **pelo menos um** entre `AppID Steam`, `Caminho` ou `Comando`.

### Exemplos

#### 1) Jogo Steam (AppID)

- AppID: `413150`
- Caminho: *(vazio)*
- Comando: *(vazio)*

#### 2) Steam com wrapper (MangoHud/GameMode/etc.)

- AppID: `413150`
- Comando: `mangohud %command%`

O RocketTui substitui `%command%` pelo comando de launch da Steam.

#### 3) Jogo/execução não-Steam

- Caminho: `/caminho/para/jogo`

#### 4) Abrir uma TUI/app qualquer

- Comando: `btop`

## Gamescope (exemplos)

O RocketTui não força gamescope — ele te deixa no controle. Use o campo **Comando** (e `shell: true` quando precisar de variável de ambiente).

### Steam Gamepad UI no Gamescope

```json
{
  "name": "Steam (Gamepad UI)",
  "command": "gamescope -e -- steam -gamepadui"
}
```

### Firefox no Gamescope (Wayland)

```json
{
  "name": "Firefox (Gamescope)",
  "command": "MOZ_ENABLE_WAYLAND=1 gamescope --expose-wayland -W 1920 -H 1080 -f -- firefox",
  "shell": true
}
```

### Jogo com Gamescope

```json
{
  "name": "Meu Jogo",
  "path": "/caminho/para/jogo",
  "command": "gamescope -W 1920 -H 1080 -f -- %command%"
}
```

### Steam AppID + Gamescope + MangoHud

```json
{
  "name": "Stardew Valley (Gamescope)",
  "appid": "413150",
  "command": "mangohud gamescope -W 1920 -H 1080 -f -- %command%"
}
```

> Dica: ajuste `-W/-H` para a sua resolução/monitor.

## Configuração e dados

Por padrão o RocketTui usa:

- Config: `~/.config/rockettui/games.json`
- Dados/logs: `~/.local/share/rockettui/`

Compatibilidade:

- Também lê config legado em `~/.config/tuilauncher/games.json` (se existir)
- Variáveis de ambiente: `ROCKETTUI_CONFIG` / `TUILAUNCHER_CONFIG`

## Estrutura do projeto

```text
.
├── assets/                  # print de exemplo + ícone do app
├── tools/                   # scripts utilitários (preview, geração de capas)
├── tuilauncher_app/         # código do app (UI, runner, config, arte)
│   └── assets/covers/       # 500 capas pixel art pré-geradas
├── games.json               # exemplo de biblioteca
├── install.sh               # instalador
├── uninstall.sh             # desinstalador
├── rockettui                # entrypoint local
└── tuilauncher              # alias compatível
```

## Desenvolvimento local

Rodar sem instalar:

```bash
./rockettui
```

Preview rápido (frame ANSI):

```bash
./rockettui --preview 140x40
```

Gerar capas pixel art (opcional, usa Pillow):

```bash
python3 tools/build_icons.py
```

## Contribuição / Ideias

O RocketTui foi feito para ser simples de customizar. Ideias legais para evoluir:

- integração com bibliotecas (Steam/Heroic/Lutris)
- temas de cores
- mais layouts de cards
- importadores automáticos
- porte para Rust
- mudança de idioma para inglês

Se você curtiu a ideia, deixa uma ⭐ no repositório e monta sua vitrine retrô no terminal.
