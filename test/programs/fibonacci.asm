; R0 and R1 are consecutive Fibonacci terms, modulo 256.
    LDI R1, 1
show:
    OUT R0
    MOV R2, R0
    ADD R2, R1
    MOV R0, R1
    MOV R1, R2
    JMP show
