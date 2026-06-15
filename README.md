# 🌸 Daily Tasks — Tarefas com notificação no Telegram

App fofo de tarefas para Windows. Quando uma tarefa vence, aparece um
popup na sua tela secundária (canto superior direito) e você recebe
uma mensagem no Telegram.

---

## 1. Pré-requisitos

- **Python 3.10+** instalado no Windows ([python.org](https://www.python.org/downloads/))
  - Durante a instalação, marque a opção **"Add Python to PATH"**.

---

## 2. Configuração (já feita)

O `config.json` já está preenchido com:
- Token e chat_id do Telegram
- URL e chave do Supabase (banco de dados na nuvem, usado para sincronizar
  as tarefas entre Windows, Telegram e o app do tablet)

```json
{
  "telegram_token": "8778787358:AAE5QidfrHNczVwIX1KPwPO_VjsajF2VBjA",
  "chat_id": "1818373790",
  "monitor_position": "top_right_secondary",
  "supabase_url": "https://utoznypohsjlkpjqmwog.supabase.co/rest/v1",
  "supabase_key": "sb_publishable_9OQ1g4luzO3zoiOOrb5TeQ_e4gYcKvf"
}
```

Não precisa alterar nada, a menos que troque de bot ou de projeto Supabase.

---

## 3. Instalar dependências

Abra o **PowerShell** ou **Prompt de Comando** na pasta do projeto e rode:

```bash
pip install -r requirements.txt
```

---

## 4. Testar o app

Ainda na pasta do projeto:

```bash
python daily_tasks.py
```

- O app abre minimizado na **bandeja do sistema** (ícone perto do relógio, 💖).
- Clique com o botão direito no ícone para **Abrir** a janela de tarefas.
- Adicione uma tarefa com horário próximo (1-2 minutos no futuro) para testar.
- Clique em **"🧪 Testar conexão Telegram"** para confirmar que o chat_id está certo.

---

## 5. Iniciar automaticamente com o Windows

Dê **dois cliques** em:

```
instalar_inicializacao.bat
```

Isso cria um atalho na pasta de Inicialização do Windows, que abre o app
de forma silenciosa (sem janela preta de console) sempre que você ligar
o computador.

Para desativar: vá em `Win + R` → digite `shell:startup` → apague o
atalho `DailyTasks.lnk`.

---

## 6. Como usar

- O app abre como um **widget "to do list" flutuante** na sua tela secundária.
- **Arraste** pela barra de título (onde está "to do list 🐰") para mover para
  onde quiser — a posição é salva automaticamente.
- Adicione tarefas pelo campo na parte inferior (texto + horário `HH:MM`) e clique em ➕.
- Quando o horário de uma tarefa chegar:
  - A linha da tarefa fica **destacada em amarelo** no widget.
  - Você recebe uma **mensagem no Telegram**.
- Marque o checkbox ✓ para concluir, ou clique em ✕ para excluir.
- Clique no botão **"—"** no canto superior direito para **minimizar para a bandeja**
  (o app continua rodando, não fecha).
- Para abrir de novo: clique com botão direito no ícone da bandeja → **Abrir lista**.
- Para fechar de vez: botão direito no ícone da bandeja → **Sair**.

---

## Observações

- Se você só tem **um monitor**, o widget aparece na tela principal (canto superior direito).
- As tarefas agora ficam salvas **na nuvem (Supabase)**, não mais em `tasks.json` local.
- O app verifica/sincroniza a lista a cada **15 segundos** — qualquer tarefa criada
  no Windows, no app do tablet (em breve) ou via Telegram aparece em todos os
  dispositivos dentro desse intervalo.
- Requer conexão com a internet para funcionar.