# Financeiro — tesouraria

## 1. Antes de começar

Escolha a instituição correta no cabeçalho. O Financeiro está disponível para os perfis **Tesouraria** e **Administrador** da casa, além do superadministrador técnico, somente quando o módulo está habilitado. O plano Piloto inclui o Financeiro desde a v0.5.0. Nenhuma conta, contribuição ou mensalidade é criada automaticamente ao atualizar o sistema.

Use somente dados fictícios na POC.

## 2. Definir a contribuição de um sócio

1. Em **Sócios**, confira a situação e modalidade de contribuição:
   - **Mensal:** valor positivo acordado com o sócio.
   - **Isento:** compromisso de valor zero, com registro mensal.
   - **Espontânea:** não gera mensalidades; contribuições são registradas em Doações.
   - **A definir:** ainda não há compromisso; regularize antes de gerar mensalidades.
2. Abra **Financeiro → Contribuições**, pesquise por nome ou matrícula e abra o sócio.
3. Clique em **Nova vigência** e informe a competência inicial, valor e dia do vencimento (1 a 28; sugestão: 10). Para Isento ou Espontânea, o valor é zero. Opcionalmente anote a decisão.
4. Para reajustar o valor, crie uma nova vigência posterior à última e às mensalidades já geradas. O histórico fica preservado. Não se altera uma vigência anterior.
5. Para mudar de modalidade, altere primeiro o cadastro do sócio e registre a nova vigência. Enquanto a modalidade e o compromisso não forem compatíveis, o sistema não cria cobranças para esse sócio.

## 3. Gerar e consultar mensalidades

Abra **Mensalidades → Gerar mensalidades**, escolha o mês/ano e confirme. Para cada sócio atualmente ativo e ingressado até o mês, o programa usa o compromisso vigente da mesma modalidade, se existir. Sócios espontâneos não recebem cobranças; sócios sem compromisso válido ficam pendentes de configuração. A competência de ingresso recebe valor integral, sem rateio. Para isentos também é necessário registrar a vigência zero.

Gerar novamente a mesma competência não duplica nem altera mensalidades. Selecione outra competência para gerar mês anterior ou antecipado, sempre verificando a situação dos sócios. Nesta POC não se reconstrói automaticamente o histórico de períodos de inatividade; títulos já gerados, inclusive antecipados, são preservados.

| Situação | Significado |
| --- | --- |
| Em aberto | Aguardando recebimento ou abono. |
| Vencida | Em aberto e a data de vencimento já passou. |
| Pago | Houve recebimento integral. |
| Isento | Não existia obrigação naquele mês, valor zero. |
| Abonado | Existia obrigação, mas a tesouraria dispensou integralmente a cobrança; o valor original e o motivo permanecem. |

## 4. Registrar pagamentos e abonos

Localize o sócio em **Contribuições** ou em **Mensalidades**. Em **Registrar recebimento**, selecione uma ou várias competências abertas do mesmo sócio. O sistema soma os valores, registra um recebimento e quita as mensalidades correspondentes. Informe a data em que o valor foi efetivamente recebido, a forma e, se necessário, a referência. É permitido quitar mensalidades passadas ou antecipadas já geradas.

Se a casa decidir dispensar uma cobrança, clique em **Abonar**, informe o motivo e confirme. Não registre como pago se não recebeu dinheiro.

Não há edição, exclusão, estorno, recebimento parcial, desconto parcial, saldo credor, emissão de recibo, integração bancária ou cobrança automática nesta versão. Revise todos os campos antes de confirmar.

## 5. Doações

Em **Doações → Registrar doação**, informe data, valor efetivamente recebido e forma. O doador é opcional e pode ser uma pessoa sem cadastro. Uma doação nunca dá baixa em uma mensalidade. Evite registrar a mesma doação mais de uma vez.

## 6. Visão financeira

A visão financeira separa mensalidades por competência (total original gerado, pago, aberto, abonado e isentos) de entradas efetivas no mês (recebimentos e doações pela data registrada). Por isso, o valor recebido no mês pode ser diferente das mensalidades daquele mês já quitadas. Consulte o histórico do sócio, a lista de mensalidades e a lista de recebimentos por mês. Relatórios contábeis, conciliação e indicadores de adimplência consolidados ficam para uma próxima entrega.

## 7. Roteiro de homologação com dados fictícios

- Cadastre um sócio mensal, um isento e um espontâneo. Registre as vigências de R$ 100 e R$ 0 dos dois primeiros.
- Gere dois meses e repita um deles; confirme que não duplica.
- Quite duas mensalidades de R$ 100 em um único recebimento de R$ 200.
- Gere outro mês, abone uma mensalidade aberta e confirme que não houve entrada de dinheiro.
- Registre uma doação de R$ 30 e confira os valores separados na visão financeira.
- Altere a contribuição para R$ 120 em uma vigência posterior a todos os títulos gerados. Gere o mês correspondente e confirme que os títulos antigos mantêm R$ 100.
- Troque de instituição e confirme que nenhum lançamento da primeira aparece na outra.
