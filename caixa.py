
class ContaBancaria:
    def __init__(self):
        self.saldo = 1000
        self.extrato = []

    def consultar_saldo(self):
        print(f"Saldo atual: R$ {self.saldo:.2f}")

    def depositar(self):
        valor = float(input("Valor do deposito: R$ "))
        if valor > 0:
            self.saldo += valor
            self.extrato.append(f"Deposito: R$ {valor:.2f}")
            print("Deposito realizado!")
        else:
            print("Valor invalido!")

    def sacar(self):
        valor = float(input("Valor do saque: R$ "))
        if valor <= 0:
            print("Valor invalido!")
        elif valor > self.saldo:
            print("Saldo insuficiente!")
        else:
            self.saldo -= valor
            self.extrato.append(f"Saque: R$ {valor:.2f}")
            print("Saque realizado!")

    def mostrar_extrato(self):
        print("\n===== EXTRATO =====")
        if len(self.extrato) == 0:
            print("Nenhuma movimentacao.")
        else:
            for movimento in self.extrato:
                print(movimento)
        self.consultar_saldo()


def fazer_login():
    usuario_correto = "admin"
    senha_correta = "1234"

    for tentativa in range(3):
        print("\n===== LOGIN =====")
        usuario = input("Usuario: ")
        senha = input("Senha: ")

        if usuario == usuario_correto and senha == senha_correta:
            print("Login realizado com sucesso!")
            return True

        print("Usuario ou senha incorretos!")

    print("Numero de tentativas excedido.")
    return False


def mostrar_menu():
    print("\n===== CAIXA ELETRONICO =====")
    print("1 - Consultar saldo")
    print("2 - Depositar")
    print("3 - Sacar")
    print("4 - Ver extrato")
    print("0 - Sair")


if fazer_login():
    conta = ContaBancaria()

    while True:
        mostrar_menu()
        opcao = input("Escolha: ")

        if opcao == "1":
            conta.consultar_saldo()
        elif opcao == "2":
            try:
                conta.depositar()
            except ValueError:
                print("Digite um numero valido!")
        elif opcao == "3":
            try:
                conta.sacar()
            except ValueError:
                print("Digite um numero valido!")
        elif opcao == "4":
            conta.mostrar_extrato()
        elif opcao == "0":
            print("Programa encerrado!")
            break
        else:
            print("Opcao invalida!")
