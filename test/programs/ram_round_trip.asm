; Load the byte back through register-indirect addressing and display it.
    LDI R1, 0x96
    LDI R2, 0xE1
    ST R1, [0xE1]
    LD R3, [R2]
    OUT R3
    HLT
