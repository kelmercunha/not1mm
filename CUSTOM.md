# NOT1MM — branch `custom` (PP5KE)

Esta branch é o NOT1MM do K6GTE com algumas melhorias. **Sem configurar nada,
ela funciona como o NOT1MM normal**: cada mudança de comportamento é uma opção
em **Settings → Custom**, desligada por padrão.

## Instalação (Linux, com pipx)

```bash
pipx install "git+https://github.com/kelmercunha/not1mm.git"
```

A branch principal deste repositório é a `custom`. A branch `master` é o NOT1MM
original do K6GTE, sem mudanças.

## Sempre ativas (correções)

- **Filtros no bandmap** (menu de contexto): *Show Only Multipliers*,
  *Show Only Non-Multipliers* e *Mult+QSO*. A marca da frequência de CQ nunca é
  escondida.
- **Logs antigos**: QSOs gravados antes da 26.12.13 com modo USB/LSB/CW-R são
  convertidos (SSB/CW) ao abrir o log, para dupes e multiplicadores funcionarem.
  Antes é feita uma cópia `<log>.antes_modos`.
- **Layout das janelas**: fechar pelo X guarda a posição e o tamanho das janelas
  soltas e encaixadas, e a divisão do Log Display.
- **Janela do cluster**: texto normal (só os comandos enviados em negrito); login
  e spots usam o *Call* do Station Settings.

## Opções (Settings → Custom)

| Opção | O que faz |
|---|---|
| Play voice macros on | Toca as macros de voz pelo PipeWire nessa saída (ex.: a placa ligada à entrada DATA do rádio). Vazio: usa o *Sound device* da aba Audio. |
| Mute this mic while playing | Silencia esse microfone (e loopbacks) enquanto a macro toca. |
| Cluster: accept spots of mode | Em todas as bandas do conteste: *All* (sem filtro), *Contest mode* (automático: conteste SSB → SSB, CW → CW, misto → SSB + CW), *SSB*, *CW* ou *SSB + CW*. Spots digitais só passam em *All*. |
| Bandmap: hide modes the contest does not use | Conteste SSB (ex.: CQWW SSB): esconde CW e digitais. Conteste CW (ex.: CQWW CW): esconde SSB e digitais. Conteste misto (ex.: ARRL 10): esconde só os digitais. |
| S&P: show the spotted station above the callsign | Ao girar o dial, mostra acima do campo do indicativo a estação spotada na frequência: verde (dá para trabalhar; um clique preenche) ou vermelho (dupe). Ao mudar o VFO 200 Hz ou mais, os campos são limpos. |
| Arrow keys jump only to spots shown by the filters | As setas pulam de estação em estação seguindo o filtro escolhido no menu do bandmap (*Show Only Multipliers*, *Non-Multipliers* ou *Mult+QSO*). |
| F1 calls CQ without Shift | F1 sozinho chama CQ; Shift+F1 faz o F1 normal. |
| Spot S&P contacts on the cluster | Envia ao cluster um spot de cada QSO em S&P (o mesmo que a caixinha *Spot S&P*). |
| Connect to the cluster at startup | Conecta ao cluster ao abrir, se a janela do cluster estiver aberta. |
| Check Partial: only the Master list | Mostra só a lista Master, com fonte grande (vale ao reiniciar). |

O modo de cada spot vem do comentário do cluster (CW, FT8, RTTY...) ou, sem
comentário, do plano de banda (trecho de CW, de digitais ou de fonia).
Contestes RTTY não são filtrados.
