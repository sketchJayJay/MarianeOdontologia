# Validação da entrega

Versão 1.0.0 · 7 de dezembro de 2026.

## Verificado

**14 testes de integração aprovados** por `python -m unittest discover -s tests -v`:

1. Páginas principais, abas do paciente, templates e recursos estáticos locais.
2. Aprovação de orçamento sem criar lançamento financeiro e sem duplicar o plano.
3. Cobranças existentes não duplicadas; soma das parcelas preservada e vencimento no último dia do mês.
4. Cobrança sem status explícito cria conta a receber, sem histórico de pagamento.
5. Rateio de centavos entre vários procedimentos e parcelas, incluindo recebimento parcial de R$ 0,01.
6. Pagamento parcial, quitação, recusa de valores acima do saldo e recusa de nova baixa em lançamento quitado.
7. Recebimento pelo plano abatendo as cobranças existentes.
8. Resumo mensal considerando a data de recebimento e os pagamentos parciais.
9. Conflitos de agenda, pacientes e profissionais diferentes, horários consecutivos, sobreposição na remarcação e consultas que atravessam o início do filtro.
10. Conflitos pela ficha, cancelamento, reativação, horário inválido e bloqueio no banco de dados.
11. Proteção de formulário e restrição de acesso do perfil de recepção ao financeiro e às configurações administrativas.
12. Anamnese, evolução, impressões clínicas e persistência/validação dos registros no odontograma.
13. Backup contendo banco/fotos e reinicialização preservando usuários, profissional e lançamentos.
14. Pesquisa que reconhece acentos, exportações financeiras CSV/Excel/PDF e validação de redirecionamento interno.

**Verificações adicionais:**

- Sintaxe Python validada nos módulos, entradas de execução e script de backup.
- JavaScript validado com Node em 19 páginas renderizadas, com 23 scripts e manipuladores inline; arquivos JavaScript locais também conferidos. Nenhum erro de sintaxe ou formulário aninhado identificado nessa verificação.
- Dependências Python fixadas e resolução conferida com instalação simulada em ambiente limpo.
- Inicialização com Gunicorn, endpoint `/health` e primeiro acesso verificados em banco temporário.
- Pacote sem banco de dados, sem uploads, sem usuários de produção e sem registros de pacientes.

## Limites da verificação

A inspeção visual e a interação em navegador não puderam ser concluídas nesta sessão. Os layouts responsivos foram implementados, e a renderização HTML/JavaScript foi verificada pelos métodos acima; a revisão visual após a implantação permanece pendente.

O build Docker não foi executado neste ambiente. A aplicação foi iniciada com Gunicorn e as dependências foram resolvidas; a implantação final precisa ser verificada no Coolify.

Não houve emissão de cobrança real nem teste com uma conta Asaas. As mensagens de WhatsApp abrem para envio pela equipe. Assinatura por toque e impressão devem ser conferidas no aparelho e impressora utilizados pela clínica.
