# Demonstração para donos de barbearia

Roteiro de 15 a 20 minutos com a **Barbearia Navalha de Ouro**, que já abre com um mês de movimento.

## Antes da apresentação

1. **Zere a demonstração no dia** (ou na véspera):

   ```bash
   deploy/demo/reset.sh
   ```

   O script apaga os bancos, sobe tudo de novo e espera os serviços ficarem prontos (alguns minutos).
   As datas são relativas ao dia do reset, e o teste grátis da barbearia acaba **5 dias depois**: depois
   disso, o Billing tira a barbearia do ar. Com o assistente, use `deploy/demo/reset.sh --profile ai`.
2. Espere um minuto para os eventos do histórico serem processados e, no
   [Mailpit](http://localhost:8025), apague as mensagens (*Delete all*): o histórico gera um e-mail de
   confirmação por agendamento.
3. Deixe abertas três abas: a página da barbearia (http://localhost:8080/barbearia-navalha-de-ouro), o
   painel (http://localhost:8080/painel, usuário `barbearia`, senha `vagacerta`) e o Mailpit.

### O que a barbearia já tem

| Onde | O que aparece |
|---|---|
| Últimos 30 dias | Cerca de 300 atendimentos dos dois barbeiros, ~10% de faltas, ocupação perto de 50% e pico no fim da tarde (17h às 19h) |
| Próximos 14 dias | Cerca de 85 agendamentos, mais cheios nos primeiros dias, alguns cancelamentos e **1 recuperado pela fila** (R$ 45,00) |
| Agenda | Almoço do Diego (12h30 às 13h30) e uma folga do Rafael num dia de semana, como bloqueios |
| Dia lotado | O próximo dia de trabalho do Diego está cheio, com três pessoas na lista de espera |
| Clientes | Uns 30 clientes; os fixos voltam várias vezes, e Igor Batista, Wesley Cunha e Caio Mendes concentram as faltas |
| Assinatura | Plano Equipe em teste grátis |

Os clientes têm e-mails `@example.com` e celulares fictícios. Os e-mails vão só para o Mailpit.

## Roteiro

1. **O cliente agenda sozinho.** Na página da barbearia, escolha serviço, barbeiro e horário, e preencha
   nome, e-mail e celular. Mostre o e-mail de confirmação no Mailpit e a página do agendamento, onde o
   cliente cancela sem precisar mandar mensagem. Ponto de venda: sem troca de mensagens e sem horário
   duplicado.
2. **A agenda do dia.** No painel, a agenda de cada barbeiro, com o almoço do Diego bloqueado. Mostre
   **Novo agendamento** (encaixe de quem chega no balcão ou liga), **Bloquear horário** e **Remarcar**.
3. **A cadeira não fica vazia.** Vá até o dia lotado do Diego e cancele um horário. A vaga vai para o
   primeiro da fila, o Vinícius Moraes: no Mailpit chega "Uma vaga abriu", e o botão "Quero esse horário"
   abre a oferta com contagem regressiva. Enquanto ela está aberta, o painel mostra o horário como
   "Oferta da fila"; ao confirmar, vira agendamento. Se ninguém confirmar em 15 minutos, a vaga passa
   para o próximo.
4. **Próximos 14 dias.** Agendamentos confirmados, cancelamentos, receita prevista, ocupação e quanto a
   fila recuperou. O cancelamento do passo 3 já aparece aqui.
5. **Últimos 30 dias.** Atendimentos, taxa de faltas, ocupação média e o mapa dos horários mais
   procurados: ajuda a decidir quando abrir mais horários ou chamar mais um barbeiro.
6. **Clientes.** Quem volta, quantas vezes e quem falta. Clicando no nome de um cliente na agenda, o
   histórico do agendamento mostra tudo o que aconteceu com ele (o do Leonardo Teixeira, que veio da
   fila, mostra a oferta e a confirmação).
7. **Configurações.** Endereço do link próprio (`/barbearia-navalha-de-ouro`), telefone, serviços,
   barbeiros, expediente e regras: antecedência mínima, prazo para o cliente cancelar e intervalo entre
   atendimentos.
8. **Minha assinatura.** Plano, dias de teste restantes, troca de plano e cancelamento.

O comparecimento ("veio" ou "faltou") é marcado na agenda depois do horário; no histórico semeado ele já
está registrado, e os números do passo 5 saem dele.

## O que depende de contas externas

- **WhatsApp.** Precisa de uma conta de desenvolvedor da Meta com o número de teste, os modelos de
  mensagem aprovados e o seu celular cadastrado como destinatário de teste (o número de teste só envia
  para destinatários cadastrados). Coloque `WHATSAPP_TOKEN` e `WHATSAPP_PHONE_NUMBER_ID` no `.env`. O
  reset sobe o Notification **sem** o token, para o histórico não mandar mensagem a celulares
  fictícios; depois do passo 2 de preparação, ligue com `docker compose up -d notification` e agende,
  no passo 1, com o seu celular. Esse envio ainda não foi validado com modelos aprovados.
- **Pagamento da assinatura.** Usa o sandbox do Asaas (`ASAAS_API_KEY` e `ASAAS_WEBHOOK_TOKEN` no
  `.env`). Sem a chave, assinar mostra "Pagamentos desligados"; mostre só a tela.
  Para a situação mudar sozinha depois do pagamento, o webhook do Asaas precisa alcançar o sistema por
  um domínio ou túnel. É ambiente de testes: nenhuma cobrança é real.

## O que não prometer

O sistema não cobra sinal nem recebe o pagamento do corte pelo cliente, não emite nota fiscal, não tem
app instalável, comissão por barbeiro, caixa, pacotes de fidelidade nem login próprio para cada
barbeiro. Esses itens estão em [melhorias.md](melhorias.md). O assistente que agenda conversando roda
no site (perfil `ai`), não no WhatsApp.
