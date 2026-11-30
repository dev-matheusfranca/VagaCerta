# Modelos de mensagem do WhatsApp

O Notification envia estes modelos pela WhatsApp Cloud API. Cadastre cada um no WhatsApp Manager
(Meta Business) com **exatamente** o nome abaixo, categoria **Utilidade**, idioma **Português (BR)**
(`pt_BR`) e parâmetros posicionais. Só modelos aprovados são enviados. A Meta recusa modelos que
começam ou terminam com parâmetro, por isso os textos abaixo não fazem isso.

Parâmetros comuns, na ordem em que o serviço os envia:

| Parâmetro | Conteúdo | Exemplo |
|---|---|---|
| `{{1}}` | Primeiro nome do cliente | Maria |
| `{{2}}` | Serviço | Corte masculino |
| `{{3}}` | Estabelecimento | Barbearia Navalha de Ouro |
| `{{4}}` | Dia e horário, no fuso do estabelecimento | quarta, 9 de janeiro, às 09:00 |
| `{{5}}` | Link do agendamento (na vaga da lista de espera, link da oferta) | https://vagacerta.dev/agendamentos/5d6e7f80-9a1b-4c2d-8e3f-4a5b6c7d8e9f |

## `vagacerta_confirmacao`

```
Olá, {{1}}! Seu horário de {{2}} em {{3}} está confirmado para {{4}}.
Veja os detalhes ou cancele em {{5}} se não puder ir.
```

## `vagacerta_lembrete`

```
Olá, {{1}}! Passando para lembrar do seu horário de {{2}} em {{3}}: {{4}}.
Se não puder ir, cancele em {{5}} para liberar a vaga para outra pessoa.
```

## `vagacerta_cancelamento`

```
Olá, {{1}}. Seu horário de {{2}} em {{3}}, {{4}}, foi cancelado.
Detalhes em {{5}}. Quando quiser, é só agendar de novo.
```

## `vagacerta_remarcacao`

```
Olá, {{1}}! Seu horário de {{2}} em {{3}} foi remarcado para {{4}}.
Veja os detalhes ou cancele em {{5}} se não puder ir.
```

## `vagacerta_vaga`

Tem um parâmetro a mais: `{{6}}` é o horário-limite para confirmar (exemplo: 13:00).

```
Olá, {{1}}! Abriu uma vaga de {{2}} em {{3}}, {{4}}, e guardamos para você até as {{6}}.
Confirme em {{5}}. Depois disso, ela passa para a próxima pessoa da fila.
```
