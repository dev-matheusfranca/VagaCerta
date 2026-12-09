<script setup lang="ts">
import LegalPage from '../components/LegalPage.vue'
import { COMPANY, PRIVACY_EMAIL } from '../config'
</script>

<template>
  <LegalPage title="Política de privacidade">
    <p>
      Esta política explica quais dados pessoais o VagaCerta ({{ COMPANY.legalName }}, CNPJ
      {{ COMPANY.cnpj }}) trata, para quê, por quanto tempo e como você exerce seus direitos, conforme
      a Lei Geral de Proteção de Dados (Lei 13.709/2018, LGPD).
    </p>

    <h2>1. Quem decide sobre os seus dados</h2>
    <ul>
      <li>
        <strong>Você agendou um horário:</strong> o estabelecimento onde você agendou é o controlador
        dos seus dados. O VagaCerta é o operador: trata os dados em nome dele, só para o agendamento
        funcionar.
      </li>
      <li>
        <strong>Você é dono ou equipe de um estabelecimento:</strong> o VagaCerta é o controlador dos
        dados da sua conta.
      </li>
    </ul>

    <h2>2. Quais dados tratamos</h2>
    <ul>
      <li>
        <strong>Clientes que agendam:</strong> nome, e-mail, celular, serviço, profissional, data e
        horário, cancelamentos, remarcações, comparecimento e a posição na lista de espera.
      </li>
      <li>
        <strong>Donos e equipe:</strong> nome, e-mail, senha (guardada só como código irreversível),
        dados do estabelecimento, fotos enviadas e dados da assinatura. Os dados de cartão ficam com o
        parceiro de pagamentos, não com o VagaCerta.
      </li>
      <li>
        <strong>Dados técnicos:</strong> endereço IP, navegador e registros de acesso e de erro, usados
        para segurança e para manter o serviço funcionando.
      </li>
    </ul>

    <h2>3. Para que usamos</h2>
    <ul>
      <li>Fazer, lembrar, remarcar e cancelar agendamentos e oferecer vagas da lista de espera.</li>
      <li>
        Enviar confirmações e lembretes por e-mail e WhatsApp e avisar o estabelecimento sobre o que
        acontece na agenda.
      </li>
      <li>Mostrar ao estabelecimento a agenda, os clientes, as faltas e os números do negócio.</li>
      <li>Cobrar a assinatura, prevenir fraudes e cumprir obrigações legais.</li>
    </ul>
    <p>
      As bases legais são a execução do contrato (o agendamento e a assinatura), o legítimo interesse
      (segurança e melhoria do serviço) e o cumprimento de obrigação legal. Não vendemos dados e não
      usamos os dados dos clientes para propaganda.
    </p>

    <h2>4. Com quem compartilhamos</h2>
    <p>Só com quem é necessário para o serviço funcionar, sob contrato e com o mínimo de dados:</p>
    <ul>
      <li>o estabelecimento onde você agendou;</li>
      <li>provedor de hospedagem dos servidores;</li>
      <li>provedor de envio de e-mail;</li>
      <li>Meta (WhatsApp), quando o estabelecimento usa avisos pelo WhatsApp;</li>
      <li>parceiro de pagamentos, para a assinatura dos estabelecimentos;</li>
      <li>serviço de monitoramento, que recebe registros técnicos para detectarmos falhas;</li>
      <li>
        sistemas que o próprio estabelecimento conectar à agenda dele (integrações), sob
        responsabilidade dele.
      </li>
    </ul>
    <p>Alguns desses fornecedores podem guardar dados fora do Brasil, com as garantias da LGPD.</p>

    <h2>5. Por quanto tempo guardamos</h2>
    <ul>
      <li>
        Agendamentos: enquanto a conta do estabelecimento existir, para o histórico dele, ou até o
        cliente pedir a exclusão.
      </li>
      <li>
        Cópias técnicas (avisos, lista de espera, eventos e entregas de integrações): apagadas
        automaticamente 30 dias depois do horário.
      </li>
      <li>Backups: 14 dias.</li>
      <li>Dados de cobrança: pelo prazo que a lei fiscal exige.</li>
    </ul>
    <p>
      O registro de auditoria de cada agendamento guarda só códigos internos, sem nome, e-mail ou
      telefone.
    </p>

    <h2>6. Seus direitos</h2>
    <p>
      Você pode pedir a confirmação de que tratamos seus dados, o acesso, a correção, a exclusão, a
      portabilidade e informações sobre o compartilhamento, e pode retirar um consentimento dado.
    </p>
    <ul>
      <li>
        <strong>Clientes:</strong> fale com o estabelecimento onde você agendou. Ele apaga seus dados
        pelo painel na hora. Se preferir, escreva para
        <a :href="`mailto:${PRIVACY_EMAIL}`">{{ PRIVACY_EMAIL }}</a> e encaminhamos o pedido.
      </li>
      <li>
        <strong>Donos e equipe:</strong> escreva para
        <a :href="`mailto:${PRIVACY_EMAIL}`">{{ PRIVACY_EMAIL }}</a>.
      </li>
    </ul>
    <p>Respondemos em até 15 dias. Você também pode reclamar à ANPD (gov.br/anpd).</p>

    <h2>7. Segurança</h2>
    <p>
      Usamos conexão criptografada (HTTPS), senhas guardadas de forma irreversível, acesso restrito por
      estabelecimento, servidores sem portas expostas além do site e backup diário. Se acontecer um
      incidente que possa causar risco a você, avisaremos você e a ANPD.
    </p>

    <h2>8. Cookies</h2>
    <p>
      Usamos só o que é necessário para o login funcionar. Não usamos cookies de propaganda nem de
      rastreamento de terceiros.
    </p>

    <h2>9. Mudanças e contato</h2>
    <p>
      Avisaremos mudanças importantes nesta política. Encarregado de dados (DPO):
      <a :href="`mailto:${PRIVACY_EMAIL}`">{{ PRIVACY_EMAIL }}</a>.
    </p>
  </LegalPage>
</template>
