<script setup lang="ts">
import LegalPage from '../components/LegalPage.vue'
import { COMPANY, SUPPORT_EMAIL } from '../config'
</script>

<template>
  <LegalPage title="Termos de uso">
    <p>
      Estes termos valem para quem usa o VagaCerta, serviço de agendamento online oferecido por
      {{ COMPANY.legalName }}, CNPJ {{ COMPANY.cnpj }} ("VagaCerta"). Ao criar uma conta ou agendar um
      horário, você concorda com eles e com a
      <RouterLink :to="{ name: 'privacy' }">Política de privacidade</RouterLink>.
    </p>

    <h2>1. O serviço</h2>
    <p>
      O VagaCerta permite que estabelecimentos (barbearias, salões, clínicas e similares) publiquem
      serviços, profissionais e horários, e que os clientes deles agendem, remarquem e cancelem pela
      internet, com avisos por e-mail e WhatsApp e lista de espera.
    </p>
    <p>
      O VagaCerta não presta os serviços agendados. O atendimento, o preço, a qualidade e as regras de
      cancelamento são responsabilidade de cada estabelecimento.
    </p>

    <h2>2. Conta do estabelecimento</h2>
    <ul>
      <li>Quem cria a conta precisa ter 18 anos ou mais e poder representar o estabelecimento.</li>
      <li>Os dados cadastrados (nome, endereço, serviços, preços e horários) devem ser verdadeiros.</li>
      <li>A senha é pessoal. Avise-nos se suspeitar de uso indevido da sua conta.</li>
    </ul>

    <h2>3. Planos, teste grátis e pagamento</h2>
    <ul>
      <li>Todo plano começa com 14 dias grátis, sem cartão de crédito.</li>
      <li>
        Depois do teste, o uso continua com a assinatura mensal do plano escolhido, cobrada por Pix,
        boleto ou cartão pelo nosso parceiro de pagamentos.
      </li>
      <li>
        Sem pagamento depois do teste ou com a mensalidade atrasada além da tolerância, a página do
        estabelecimento sai do ar até a regularização. Os dados continuam guardados.
      </li>
      <li>
        A assinatura pode ser cancelada a qualquer momento pelo painel, sem multa. O mês já pago não é
        devolvido, e o acesso continua até o fim dele.
      </li>
      <li>Mudanças de preço são avisadas com pelo menos 30 dias de antecedência.</li>
    </ul>

    <h2>4. Dados dos clientes do estabelecimento</h2>
    <p>
      Os dados que os clientes informam ao agendar (nome, e-mail e celular) pertencem à relação entre o
      cliente e o estabelecimento. Pela Lei Geral de Proteção de Dados (LGPD), o estabelecimento é o
      <strong>controlador</strong> desses dados, e o VagaCerta é o <strong>operador</strong>, que os
      trata só para fazer o agendamento funcionar. Por isso, o estabelecimento se compromete a:
    </p>
    <ul>
      <li>usar os dados só para atender e se comunicar com os próprios clientes;</li>
      <li>não enviar propaganda a quem não autorizou;</li>
      <li>
        atender os pedidos dos clientes sobre os dados deles, como a exclusão, que pode ser feita no
        painel, no card "Clientes".
      </li>
    </ul>

    <h2>5. Uso proibido</h2>
    <p>
      Não é permitido usar o VagaCerta para atividades ilegais, para enviar mensagens em massa não
      solicitadas, para cadastrar dados de terceiros sem autorização ou para tentar acessar dados de
      outros estabelecimentos. Contas que fizerem isso podem ser suspensas.
    </p>

    <h2>6. Disponibilidade</h2>
    <p>
      Trabalhamos para manter o serviço no ar o tempo todo, com backup diário, mas podem acontecer
      interrupções para manutenção ou por falhas de terceiros (hospedagem, e-mail, WhatsApp). Avisos por
      e-mail e WhatsApp dependem desses serviços e podem atrasar ou falhar.
    </p>

    <h2>7. Responsabilidade</h2>
    <p>
      O VagaCerta responde pelos danos que causar diretamente, limitados ao valor pago pelo
      estabelecimento nos 12 meses anteriores. Não respondemos por faltas de clientes, por atendimentos
      prestados pelo estabelecimento nem por falhas de serviços de terceiros.
    </p>

    <h2>8. Fim da conta</h2>
    <p>
      Ao cancelar, o estabelecimento pode pedir uma cópia dos seus dados em até 30 dias. Depois disso,
      os dados são apagados, exceto o que a lei obriga a guardar.
    </p>

    <h2>9. Mudanças nestes termos</h2>
    <p>
      Podemos atualizar estes termos. Mudanças importantes são avisadas por e-mail ou no painel antes de
      valer.
    </p>

    <h2>10. Contato e foro</h2>
    <p>
      Dúvidas: <a :href="`mailto:${SUPPORT_EMAIL}`">{{ SUPPORT_EMAIL }}</a>. Fica eleito o foro de
      {{ COMPANY.city }}, ressalvado o direito do consumidor de escolher o do seu domicílio.
    </p>
  </LegalPage>
</template>
