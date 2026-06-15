# Daily Tasks Android

Primeira base Android do Daily Tasks usando Kivy.

## O que ja funciona

- Listar tarefas do Supabase.
- Agrupar em Hoje, Amanha, Futuras e Feitas.
- Adicionar tarefa com texto, data `DD/MM` e hora `HH:MM`.
- Marcar como feita.
- Excluir tarefa.
- Sincronizar a cada 15 segundos.

## Antes de compilar

Crie `android_app/config.json` com os dados do Supabase. Use `config.example.json` como modelo.

Este app Android usa apenas `supabase_url` e `supabase_key`. Evite colocar token do Telegram no APK.

## Gerar APK

### Opcao recomendada: GitHub Actions

Se o WSL estiver dando problema, compile o APK na nuvem pelo GitHub Actions.

1. Suba este projeto para um repositorio no GitHub.
2. No GitHub, abra `Settings` -> `Secrets and variables` -> `Actions`.
3. Crie estes dois secrets:

```text
SUPABASE_URL
SUPABASE_KEY
```

Use os valores do seu `config.json` local.

4. Abra `Actions` -> `Build Android APK` -> `Run workflow`.
5. Quando terminar, baixe o artifact `daily-tasks-debug-apk`.

O workflow fica em:

```text
.github/workflows/build-android-apk.yml
```

### Opcao local: WSL/Linux

O Buildozer compila Android em Linux/macOS. No Windows, use WSL.

Dentro do WSL/Linux:

```bash
sudo apt update
sudo apt install -y python3-pip python3-venv git zip unzip openjdk-17-jdk
python3 -m pip install --user --break-system-packages buildozer Cython
export PATH="$HOME/.local/bin:$PATH"
mkdir -p ~/.config/pip
printf "[global]\nbreak-system-packages = true\n" > ~/.config/pip/pip.conf
rm -rf ~/DailyTasks_android
cp -r /mnt/c/Users/juvia/OneDrive/Documentos/DailyTasks/android_app ~/DailyTasks_android
cd ~/DailyTasks_android
buildozer android debug
```

Se `buildozer` ainda nao for encontrado, rode:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Para deixar permanente:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

No Ubuntu 24.04, o `pip` bloqueia instalacoes fora de ambientes virtuais por padrao. O arquivo `~/.config/pip/pip.conf` acima libera isso dentro do WSL para o Buildozer conseguir instalar as dependencias internas do `python-for-android`.

Importante: compile dentro de `~/DailyTasks_android`, nao diretamente em `/mnt/c/...`. O Buildozer precisa usar permissoes Linux como `chmod`, e isso pode falhar em pastas do Windows/OneDrive.

O APK de teste fica em:

```text
android_app/bin/
```

Para instalar com o celular conectado via USB:

```bash
buildozer android debug deploy run
```

## Proximas melhorias

- Calendario visual em vez de digitar `DD/MM`.
- Widget da tela inicial parecido com o widget do Windows. Veja `WIDGET_ANDROID.md`.
- Notificacoes Android nativas.
- Icone do app personalizado.
- Build assinado para instalar/distribuir fora do modo debug.
