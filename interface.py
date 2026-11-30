import codecs
import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

ARQUIVO_CAIXA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "caixa.py")


class ConexaoCaixa:
    """Faz a ponte entre a interface grafica e o arquivo caixa.py original."""

    def __init__(self):
        self.processo = None
        self.decodificador = codecs.getincrementaldecoder("utf-8")("replace")
        self.buffer = ""

    def iniciar(self):
        self.encerrar_forcado()

        if not os.path.exists(ARQUIVO_CAIXA):
            raise FileNotFoundError(f"Arquivo nao encontrado: {ARQUIVO_CAIXA}")

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        self.processo = subprocess.Popen(
            [sys.executable, "-u", ARQUIVO_CAIXA],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
            env=env,
            creationflags=creationflags,
        )
        self.decodificador = codecs.getincrementaldecoder("utf-8")("replace")
        self.buffer = ""
        return self._ler_ate(["Usuario: "])

    def _ler_ate(self, marcadores):
        """Le a saida do caixa.py ate encontrar um dos prompts esperados ou o fim."""
        if not self.processo or not self.processo.stdout:
            return "", True

        while True:
            for marcador in marcadores:
                if self.buffer.endswith(marcador):
                    texto = self.buffer
                    self.buffer = ""
                    return texto, False

            byte = self.processo.stdout.read(1)
            if not byte:
                restante = self.buffer + self.decodificador.decode(b"", final=True)
                self.buffer = ""
                return restante, True

            self.buffer += self.decodificador.decode(byte)

    def _enviar(self, texto):
        if not self.processo or not self.processo.stdin:
            raise RuntimeError("Processo do caixa.py nao esta ativo.")
        limpo = texto.replace("\r", "").replace("\n", "")
        self.processo.stdin.write((limpo + "\n").encode("utf-8"))
        self.processo.stdin.flush()

    def login(self, usuario, senha):
        self._enviar(usuario)
        saida_usuario, encerrou = self._ler_ate(["Senha: "])
        if encerrou:
            return False, True, "Processo encerrado inesperadamente.", saida_usuario

        self._enviar(senha)
        saida_senha, encerrou = self._ler_ate(["Escolha: ", "Usuario: "])
        saida_completa = saida_usuario + saida_senha

        if "Login realizado com sucesso!" in saida_senha:
            return True, False, "Login realizado com sucesso!", saida_completa

        if encerrou or "Numero de tentativas excedido." in saida_senha:
            return False, True, "Numero de tentativas excedido.", saida_completa

        return False, False, "Usuario ou senha incorretos!", saida_completa

    def consultar_saldo(self):
        self._enviar("1")
        saida, _ = self._ler_ate(["Escolha: "])
        saldo = self._extrair_saldo(saida)
        return saldo, f"Saldo atual: R$ {saldo}", saida

    def depositar(self, valor_texto):
        self._enviar("2")
        prompt, _ = self._ler_ate(["Valor do deposito: R$ "])
        self._enviar(valor_texto)
        resposta, _ = self._ler_ate(["Escolha: "])
        saida_completa = prompt + resposta

        if "Deposito realizado!" in resposta:
            return True, "Deposito realizado!", saida_completa
        if "Valor invalido!" in resposta:
            return False, "Valor invalido!", saida_completa
        return False, "Digite um numero valido!", saida_completa

    def sacar(self, valor_texto):
        self._enviar("3")
        prompt, _ = self._ler_ate(["Valor do saque: R$ "])
        self._enviar(valor_texto)
        resposta, _ = self._ler_ate(["Escolha: "])
        saida_completa = prompt + resposta

        if "Saque realizado!" in resposta:
            return True, "Saque realizado!", saida_completa
        if "Saldo insuficiente!" in resposta:
            return False, "Saldo insuficiente!", saida_completa
        if "Valor invalido!" in resposta:
            return False, "Valor invalido!", saida_completa
        return False, "Digite um numero valido!", saida_completa

    def ver_extrato(self):
        self._enviar("4")
        saida, _ = self._ler_ate(["Escolha: "])

        movimentos = []
        dentro_extrato = False
        for linha in saida.splitlines():
            limpa = linha.strip()
            if limpa == "===== EXTRATO =====":
                dentro_extrato = True
                continue
            if dentro_extrato:
                if limpa.startswith("Saldo atual:"):
                    break
                if limpa and limpa != "Nenhuma movimentacao.":
                    movimentos.append(limpa)

        saldo = self._extrair_saldo(saida)
        return movimentos, saldo, saida

    def sair(self):
        if self.processo and self.processo.poll() is None:
            try:
                self._enviar("0")
                saida, _ = self._ler_ate([])
                self.processo.wait(timeout=2)
                return saida
            except Exception:
                self.encerrar_forcado()
        return ""

    def encerrar_forcado(self):
        if self.processo and self.processo.poll() is None:
            try:
                self.processo.terminate()
                self.processo.wait(timeout=1)
            except Exception:
                try:
                    self.processo.kill()
                except Exception:
                    pass
        self.processo = None

    @staticmethod
    def _extrair_saldo(texto):
        match = re.search(r"Saldo atual:\s*R\$\s*([0-9]+(?:\.[0-9]+)?)", texto)
        return match.group(1) if match else "0.00"


class CaixaEletronicoApp:
    """Interface grafica em Tkinter conectada ao programa caixa.py."""

    COR_FUNDO = "#F1F5F9"
    COR_NAVY = "#0F2342"
    COR_CARD = "#FFFFFF"
    COR_BORDA = "#CBD5E1"
    COR_PRIMARIA = "#0D9488"
    COR_PRIMARIA_HOVER = "#0F766E"
    COR_AZUL = "#1D4ED8"
    COR_AZUL_HOVER = "#1E40AF"
    COR_ERRO = "#DC2626"
    COR_TEXTO = "#0F172A"
    COR_TEXTO_SUAVE = "#475569"

    def __init__(self, root):
        self.root = root
        self.root.title("Caixa Eletronico - Projeto A3")
        self.root.minsize(860, 650)
        self.root.configure(bg=self.COR_FUNDO)

        self.conexao = ConexaoCaixa()
        self.usuario_logado = ""
        self.tentativas = 0
        self.terminal_visivel = False
        self.historico_terminal = []

        self.var_usuario = tk.StringVar()
        self.var_senha = tk.StringVar()
        self.var_mostrar_senha = tk.BooleanVar(value=False)
        self.var_saldo = tk.StringVar(value="R$ 0,00")
        self.var_valor = tk.StringVar()
        self.var_status = tk.StringVar(value="Bem-vindo! Escolha uma operacao.")

        self._configurar_estilos()
        self._centralizar_janela()
        self.root.protocol("WM_DELETE_WINDOW", self._ao_fechar)

        self.container = tk.Frame(self.root, bg=self.COR_FUNDO)
        self.container.pack(fill="both", expand=True)

        self._iniciar_sessao()

    def _configurar_estilos(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

    def _centralizar_janela(self):
        self.root.update_idletasks()
        largura = min(980, self.root.winfo_screenwidth() - 60)
        altura = min(680, self.root.winfo_screenheight() - 80)
        x = max(0, (self.root.winfo_screenwidth() // 2) - (largura // 2))
        y = max(0, (self.root.winfo_screenheight() // 2) - (altura // 2))
        self.root.geometry(f"{largura}x{altura}+{x}+{y}")

    @staticmethod
    def _vincular_quebra_linha(container_pai, label, margem=0):
        def _atualizar(evento):
            largura = max(160, evento.width - margem)
            if label.winfo_exists():
                label.configure(wraplength=largura)

        container_pai.bind("<Configure>", _atualizar)

    def _iniciar_sessao(self):
        try:
            saida_inicial, _ = self.conexao.iniciar()
            self.tentativas = 0
            self.historico_terminal = []
            self._registrar_terminal(saida_inicial)
            self._mostrar_tela_login()
        except Exception as erro:
            messagebox.showerror("Erro ao iniciar", f"Nao foi possivel iniciar o caixa.py:\n{erro}")
            self.root.destroy()

    def _limpar_container(self):
        for widget in self.container.winfo_children():
            widget.destroy()
        for col in range(4):
            self.container.columnconfigure(col, weight=0)
        for row in range(4):
            self.container.rowconfigure(row, weight=0)

    def _registrar_terminal(self, texto):
        if texto:
            self.historico_terminal.append(texto)
            if hasattr(self, "txt_terminal") and self.txt_terminal.winfo_exists():
                self.txt_terminal.configure(state="normal")
                self.txt_terminal.insert("end", texto)
                self.txt_terminal.see("end")
                self.txt_terminal.configure(state="disabled")

    # ------------------------------------------------------------------
    # TELA DE LOGIN
    # ------------------------------------------------------------------
    def _mostrar_tela_login(self):
        self._limpar_container()
        self.var_usuario.set("")
        self.var_senha.set("")
        self.var_mostrar_senha.set(False)

        self.container.columnconfigure(0, weight=1)
        self.container.rowconfigure(1, weight=1)

        topo = tk.Frame(self.container, bg=self.COR_NAVY, padx=28, pady=18)
        topo.grid(row=0, column=0, sticky="ew")

        tk.Label(
            topo,
            text="CAIXA ELETRONICO",
            bg=self.COR_NAVY,
            fg="#FFFFFF",
            font=("Segoe UI", 16, "bold"),
        ).pack(side="left")

        tk.Label(
            topo,
            text="Projeto A3 · Python + caixa.py",
            bg=self.COR_NAVY,
            fg="#93C5FD",
            font=("Segoe UI", 10),
        ).pack(side="right")

        area_central = tk.Frame(self.container, bg=self.COR_FUNDO)
        area_central.grid(row=1, column=0, sticky="nsew")
        area_central.columnconfigure(0, weight=1)
        area_central.rowconfigure(0, weight=1)

        card = tk.Frame(
            area_central,
            bg=self.COR_CARD,
            highlightbackground=self.COR_BORDA,
            highlightthickness=1,
            padx=36,
            pady=30,
        )
        card.grid(row=0, column=0, padx=24, pady=24)

        tk.Label(
            card,
            text="Acesso a Conta",
            bg=self.COR_CARD,
            fg=self.COR_TEXTO,
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Entre com suas credenciais (maximo 3 tentativas).",
            bg=self.COR_CARD,
            fg=self.COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 18))

        tk.Label(
            card,
            text="Usuario",
            bg=self.COR_CARD,
            fg=self.COR_TEXTO,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")

        self.entry_usuario = tk.Entry(
            card,
            textvariable=self.var_usuario,
            font=("Segoe UI", 11),
            relief="solid",
            bd=1,
            width=34,
        )
        self.entry_usuario.pack(fill="x", ipady=7, pady=(4, 14))
        self.entry_usuario.focus_set()

        tk.Label(
            card,
            text="Senha",
            bg=self.COR_CARD,
            fg=self.COR_TEXTO,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")

        self.entry_senha = tk.Entry(
            card,
            textvariable=self.var_senha,
            font=("Segoe UI", 11),
            show="*",
            relief="solid",
            bd=1,
            width=34,
        )
        self.entry_senha.pack(fill="x", ipady=7, pady=(4, 6))

        tk.Checkbutton(
            card,
            text="Mostrar senha",
            variable=self.var_mostrar_senha,
            command=self._alternar_senha,
            bg=self.COR_CARD,
            fg=self.COR_TEXTO_SUAVE,
            activebackground=self.COR_CARD,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 12))

        self.lbl_erro_login = tk.Label(
            card,
            text="",
            bg=self.COR_CARD,
            fg=self.COR_ERRO,
            font=("Segoe UI", 9, "bold"),
            wraplength=340,
            justify="left",
        )
        self.lbl_erro_login.pack(anchor="w", pady=(0, 10))

        self.btn_entrar = tk.Button(
            card,
            text="Entrar",
            command=self._acao_login,
            bg=self.COR_PRIMARIA,
            fg="#FFFFFF",
            activebackground=self.COR_PRIMARIA_HOVER,
            activeforeground="#FFFFFF",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            pady=9,
        )
        self.btn_entrar.pack(fill="x")

        self.btn_reiniciar_login = tk.Button(
            card,
            text="Reiniciar Tentativas",
            command=self._iniciar_sessao,
            bg="#E2E8F0",
            fg=self.COR_TEXTO,
            activebackground="#CBD5E1",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            pady=7,
        )

        tk.Label(
            card,
            text="Demonstracao: usuario 'admin' | senha '1234'",
            bg=self.COR_CARD,
            fg="#64748B",
            font=("Segoe UI", 8),
        ).pack(pady=(14, 0))

        self.entry_usuario.bind("<Return>", lambda _e: self.entry_senha.focus_set())
        self.entry_senha.bind("<Return>", lambda _e: self._acao_login())

    def _alternar_senha(self):
        self.entry_senha.configure(show="" if self.var_mostrar_senha.get() else "*")

    def _acao_login(self):
        usuario = self.var_usuario.get()
        senha = self.var_senha.get()

        self._registrar_terminal(f"{usuario}\n{'*' * len(senha)}\n")
        sucesso, bloqueado, mensagem, saida = self.conexao.login(usuario, senha)
        self._registrar_terminal(saida)

        if sucesso:
            self.usuario_logado = usuario
            self._mostrar_tela_principal()
            self._atualizar_extrato_e_saldo()
            self._definir_feedback("Login realizado com sucesso!", "sucesso")
            return

        self.tentativas += 1
        if bloqueado:
            self.lbl_erro_login.configure(
                text=f"{mensagem} (3/3 tentativas usadas)."
            )
            self.entry_usuario.configure(state="disabled")
            self.entry_senha.configure(state="disabled")
            self.btn_entrar.configure(state="disabled", bg="#94A3B8")
            self.btn_reiniciar_login.pack(fill="x", pady=(8, 0))
        else:
            restantes = 3 - self.tentativas
            self.lbl_erro_login.configure(
                text=f"{mensagem} Tentativas restantes: {restantes}."
            )
            self.var_senha.set("")
            self.entry_senha.focus_set()

    # ------------------------------------------------------------------
    # TELA PRINCIPAL (CAIXA ELETRONICO)
    # ------------------------------------------------------------------
    def _mostrar_tela_principal(self):
        self._limpar_container()

        self.container.columnconfigure(0, weight=1)
        self.container.rowconfigure(1, weight=1)

        # Barra superior
        topo = tk.Frame(self.container, bg=self.COR_NAVY, padx=24, pady=14)
        topo.grid(row=0, column=0, sticky="ew")

        lado_esq = tk.Frame(topo, bg=self.COR_NAVY)
        lado_esq.pack(side="left")

        tk.Label(
            lado_esq,
            text="CAIXA ELETRONICO",
            bg=self.COR_NAVY,
            fg="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
        ).pack(side="left")

        tk.Label(
            lado_esq,
            text=f"  |  Conta: {self.usuario_logado}",
            bg=self.COR_NAVY,
            fg="#93C5FD",
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(6, 0))

        lado_dir = tk.Frame(topo, bg=self.COR_NAVY)
        lado_dir.pack(side="right")

        self.btn_terminal = tk.Button(
            lado_dir,
            text="Mostrar Terminal (caixa.py)",
            command=self._alternar_terminal,
            bg="#1E3A5F",
            fg="#E2E8F0",
            activebackground="#2B4C7E",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=6,
        )
        self.btn_terminal.pack(side="left", padx=(0, 10))

        tk.Button(
            lado_dir,
            text="Sair (0)",
            command=self._acao_sair,
            bg="#DC2626",
            fg="#FFFFFF",
            activebackground="#B91C1C",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=6,
        ).pack(side="left")

        # Corpo em 2 colunas proporcionais
        corpo = tk.Frame(self.container, bg=self.COR_FUNDO, padx=22, pady=16)
        corpo.grid(row=1, column=0, sticky="nsew")
        corpo.columnconfigure(0, weight=5, minsize=380)
        corpo.columnconfigure(1, weight=6, minsize=380)
        corpo.rowconfigure(0, weight=1)

        # Coluna Esquerda: Saldo + Feedback + Operacoes
        col_esq = tk.Frame(corpo, bg=self.COR_FUNDO)
        col_esq.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Card Saldo
        card_saldo = tk.Frame(
            col_esq,
            bg=self.COR_NAVY,
            padx=20,
            pady=16,
        )
        card_saldo.pack(fill="x", pady=(0, 10))

        linha_saldo_topo = tk.Frame(card_saldo, bg=self.COR_NAVY)
        linha_saldo_topo.pack(fill="x")

        tk.Label(
            linha_saldo_topo,
            text="SALDO DISPONIVEL",
            bg=self.COR_NAVY,
            fg="#93C5FD",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        tk.Button(
            linha_saldo_topo,
            text="Consultar (1)",
            command=self._acao_consultar_saldo,
            bg="#1E3A5F",
            fg="#FFFFFF",
            activebackground="#2B4C7E",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=3,
        ).pack(side="right")

        tk.Label(
            card_saldo,
            textvariable=self.var_saldo,
            bg=self.COR_NAVY,
            fg="#FFFFFF",
            font=("Segoe UI", 24, "bold"),
        ).pack(anchor="w", pady=(6, 0))

        # Banner de Feedback
        self.frame_feedback = tk.Frame(
            col_esq,
            bg="#DBEAFE",
            highlightbackground="#93C5FD",
            highlightthickness=1,
            padx=14,
            pady=9,
        )
        self.frame_feedback.pack(fill="x", pady=(0, 10))

        self.lbl_feedback = tk.Label(
            self.frame_feedback,
            textvariable=self.var_status,
            bg="#DBEAFE",
            fg="#1E40AF",
            font=("Segoe UI", 10, "bold"),
            anchor="w",
            justify="left",
        )
        self.lbl_feedback.pack(fill="x")
        self._vincular_quebra_linha(self.frame_feedback, self.lbl_feedback, margem=28)

        # Card Operacoes (Deposito / Saque)
        card_ops = tk.Frame(
            col_esq,
            bg=self.COR_CARD,
            highlightbackground=self.COR_BORDA,
            highlightthickness=1,
            padx=20,
            pady=16,
        )
        card_ops.pack(fill="both", expand=True)

        tk.Label(
            card_ops,
            text="Operacoes",
            bg=self.COR_CARD,
            fg=self.COR_TEXTO,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")

        lbl_instr = tk.Label(
            card_ops,
            text="Informe o valor em reais (R$) para depositar ou sacar:",
            bg=self.COR_CARD,
            fg=self.COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        )
        lbl_instr.pack(fill="x", pady=(2, 10))
        self._vincular_quebra_linha(card_ops, lbl_instr, margem=40)

        self.entry_valor = tk.Entry(
            card_ops,
            textvariable=self.var_valor,
            font=("Consolas", 14, "bold"),
            relief="solid",
            bd=1,
        )
        self.entry_valor.pack(fill="x", ipady=7)
        self.entry_valor.focus_set()

        # Atalhos rapidos de valor
        atalhos = tk.Frame(card_ops, bg=self.COR_CARD)
        atalhos.pack(fill="x", pady=(10, 12))
        for quantia in ("50", "100", "200", "500"):
            tk.Button(
                atalhos,
                text=f"R$ {quantia}",
                command=lambda q=quantia: self.var_valor.set(q),
                bg="#E2E8F0",
                fg=self.COR_TEXTO,
                activebackground="#CBD5E1",
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                cursor="hand2",
                padx=6,
                pady=4,
            ).pack(side="left", expand=True, fill="x", padx=2)

        botoes_op = tk.Frame(card_ops, bg=self.COR_CARD)
        botoes_op.pack(fill="x", pady=(2, 0))

        tk.Button(
            botoes_op,
            text="Depositar (2)",
            command=self._acao_depositar,
            bg=self.COR_PRIMARIA,
            fg="#FFFFFF",
            activebackground=self.COR_PRIMARIA_HOVER,
            activeforeground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            pady=9,
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))

        tk.Button(
            botoes_op,
            text="Sacar (3)",
            command=self._acao_sacar,
            bg=self.COR_AZUL,
            fg="#FFFFFF",
            activebackground=self.COR_AZUL_HOVER,
            activeforeground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            pady=9,
        ).pack(side="left", expand=True, fill="x", padx=(6, 0))

        # Coluna Direita: Extrato
        col_dir = tk.Frame(
            corpo,
            bg=self.COR_CARD,
            highlightbackground=self.COR_BORDA,
            highlightthickness=1,
            padx=20,
            pady=16,
        )
        col_dir.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        topo_extrato = tk.Frame(col_dir, bg=self.COR_CARD)
        topo_extrato.pack(fill="x", pady=(0, 10))

        tk.Label(
            topo_extrato,
            text="Extrato Bancario",
            bg=self.COR_CARD,
            fg=self.COR_TEXTO,
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")

        tk.Button(
            topo_extrato,
            text="Ver Extrato (4)",
            command=self._acao_ver_extrato,
            bg="#E2E8F0",
            fg=self.COR_TEXTO,
            activebackground="#CBD5E1",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
        ).pack(side="right")

        frame_lista = tk.Frame(col_dir, bg=self.COR_CARD)
        frame_lista.pack(fill="both", expand=True)

        scroll = tk.Scrollbar(frame_lista)
        scroll.pack(side="right", fill="y")

        self.txt_extrato = tk.Text(
            frame_lista,
            width=30,
            height=10,
            yscrollcommand=scroll.set,
            font=("Consolas", 10),
            bg="#F8FAFC",
            fg=self.COR_TEXTO,
            relief="solid",
            bd=1,
            padx=12,
            pady=10,
            state="disabled",
            wrap="word",
        )
        self.txt_extrato.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.txt_extrato.yview)

        self.txt_extrato.tag_configure("deposito", foreground="#047857", font=("Consolas", 10, "bold"))
        self.txt_extrato.tag_configure("saque", foreground="#B91C1C", font=("Consolas", 10, "bold"))
        self.txt_extrato.tag_configure("vazio", foreground="#64748B", font=("Segoe UI", 10, "italic"))

        # Painel recolhivel do terminal (caixa.py ao vivo)
        self.frame_terminal = tk.Frame(self.container, bg="#0B1220", padx=16, pady=8)
        tk.Label(
            self.frame_terminal,
            text="Saida ao vivo do caixa.py (terminal original)",
            bg="#0B1220",
            fg="#94A3B8",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", pady=(0, 4))

        frame_term_txt = tk.Frame(self.frame_terminal, bg="#0B1220")
        frame_term_txt.pack(fill="x")

        scroll_term = tk.Scrollbar(frame_term_txt)
        scroll_term.pack(side="right", fill="y")

        self.txt_terminal = tk.Text(
            frame_term_txt,
            width=40,
            height=5,
            yscrollcommand=scroll_term.set,
            bg="#020617",
            fg="#38BDF8",
            font=("Consolas", 9),
            relief="flat",
            state="disabled",
        )
        self.txt_terminal.pack(side="left", fill="x", expand=True)
        scroll_term.config(command=self.txt_terminal.yview)
        self.terminal_visivel = False

    def _alternar_terminal(self):
        if self.terminal_visivel:
            self.frame_terminal.grid_remove()
            self.btn_terminal.configure(text="Mostrar Terminal (caixa.py)")
            self.terminal_visivel = False
        else:
            self.frame_terminal.grid(row=2, column=0, sticky="ew")
            self.txt_terminal.configure(state="normal")
            self.txt_terminal.delete("1.0", "end")
            self.txt_terminal.insert("end", "".join(self.historico_terminal))
            self.txt_terminal.see("end")
            self.txt_terminal.configure(state="disabled")
            self.btn_terminal.configure(text="Ocultar Terminal (caixa.py)")
            self.terminal_visivel = True

    def _definir_feedback(self, mensagem, tipo="info"):
        cores = {
            "sucesso": ("#DCFCE7", "#86EFAC", "#166534"),
            "erro": ("#FEE2E2", "#FCA5A5", "#991B1B"),
            "info": ("#DBEAFE", "#93C5FD", "#1E40AF"),
        }
        fundo, borda, texto = cores.get(tipo, cores["info"])
        self.frame_feedback.configure(bg=fundo, highlightbackground=borda)
        self.lbl_feedback.configure(bg=fundo, fg=texto)
        self.var_status.set(mensagem)

    def _formatar_reais(self, valor_ponto):
        return f"R$ {valor_ponto.replace('.', ',')}"

    def _atualizar_extrato_e_saldo(self):
        self._registrar_terminal("4\n")
        movimentos, saldo, saida = self.conexao.ver_extrato()
        self._registrar_terminal(saida)

        self.var_saldo.set(self._formatar_reais(saldo))

        self.txt_extrato.configure(state="normal")
        self.txt_extrato.delete("1.0", "end")
        if not movimentos:
            self.txt_extrato.insert("end", "Nenhuma movimentacao realizada ate o momento.", "vazio")
        else:
            for item in movimentos:
                if item.startswith("Deposito:"):
                    self.txt_extrato.insert("end", f"+ {item}\n", "deposito")
                elif item.startswith("Saque:"):
                    self.txt_extrato.insert("end", f"- {item}\n", "saque")
                else:
                    self.txt_extrato.insert("end", f"{item}\n")
        self.txt_extrato.configure(state="disabled")

    def _acao_consultar_saldo(self):
        self._registrar_terminal("1\n")
        saldo, mensagem, saida = self.conexao.consultar_saldo()
        self._registrar_terminal(saida)
        self.var_saldo.set(self._formatar_reais(saldo))
        self._definir_feedback(mensagem, "info")

    def _acao_ver_extrato(self):
        self._atualizar_extrato_e_saldo()
        self._definir_feedback("Extrato atualizado.", "info")

    def _acao_depositar(self):
        valor = self.var_valor.get().strip().replace(",", ".")
        self._registrar_terminal(f"2\n{valor}\n")
        sucesso, mensagem, saida = self.conexao.depositar(valor)
        self._registrar_terminal(saida)

        self._atualizar_extrato_e_saldo()
        if sucesso:
            self.var_valor.set("")
            self._definir_feedback(mensagem, "sucesso")
        else:
            self._definir_feedback(mensagem, "erro")

    def _acao_sacar(self):
        valor = self.var_valor.get().strip().replace(",", ".")
        self._registrar_terminal(f"3\n{valor}\n")
        sucesso, mensagem, saida = self.conexao.sacar(valor)
        self._registrar_terminal(saida)

        self._atualizar_extrato_e_saldo()
        if sucesso:
            self.var_valor.set("")
            self._definir_feedback(mensagem, "sucesso")
        else:
            self._definir_feedback(mensagem, "erro")

    def _acao_sair(self):
        self._registrar_terminal("0\n")
        saida = self.conexao.sair()
        self._registrar_terminal(saida)
        self._iniciar_sessao()

    def _ao_fechar(self):
        self.conexao.encerrar_forcado()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = CaixaEletronicoApp(root)
    root.mainloop()
