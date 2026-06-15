# Widget Android da tela inicial

Sim, o Daily Tasks pode ter um widget na tela principal parecido com o widget do Windows.

## Decisao tecnica

O app Android em `android_app/main.py` usa Kivy. Ele serve bem para a tela principal do app, mas widgets de tela inicial do Android nao sao renderizados por Kivy. Eles precisam de um componente nativo Android chamado `AppWidgetProvider`.

Por isso, o caminho recomendado e:

1. Manter o app principal em Kivy para a primeira versao do APK.
2. Criar um widget nativo Android dentro do APK para a tela inicial.
3. Fazer o widget ler as tarefas do Supabase e desenhar uma versao compacta da lista.
4. Ao tocar no widget, abrir o app completo.

## Aparencia desejada

O widget deve seguir a tela atual do Windows:

- Fundo rosa externo.
- Cartao branco interno.
- Titulo `to do list` com coelhinho.
- Secoes `Hoje`, `Amanha`, `Futuras`, `Feitas`.
- Tarefas vencidas em amarelo.
- Tarefas feitas riscadas.
- Botao pequeno para abrir o app e adicionar/editar tarefas.

## Limites importantes do Android

Widgets de tela inicial usam layouts mais limitados que uma tela normal:

- Nao da para usar componentes Kivy diretamente.
- Interacoes complexas como calendario completo e edicao inline sao ruins no widget.
- O ideal e o widget mostrar a lista e abrir o app quando precisar adicionar ou editar.
- Atualizacao automatica deve ser feita com o mecanismo nativo do Android, como `AppWidgetProvider` e atualizacoes periodicas.

## Proxima implementacao

Para implementar de verdade, criar:

```text
android_app/
  android/
    src/org/juvia/dailytasks/DailyTasksWidgetProvider.kt
    res/layout/daily_tasks_widget.xml
    res/xml/daily_tasks_widget_info.xml
```

E integrar esses arquivos ao build Android. Se o widget virar prioridade principal, a opcao mais limpa e migrar o app Android para Kotlin/Jetpack Compose ou Kotlin + Views, porque o widget e o app passam a usar a mesma pilha nativa.

