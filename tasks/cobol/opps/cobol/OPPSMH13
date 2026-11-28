       01  W-MH-HCPCS-FILL13.
           03                          PIC X(35)   VALUE
               'G0451M00649079190792908329083490837'.
           03                          PIC X(35)   VALUE
               '90839908459084690847908499085390865'.
           03                          PIC X(35)   VALUE
               '90880908999610196102961039611196116'.
           03                          PIC X(35)   VALUE
               '96118961199612096150961519615296153'.
           03                          PIC X(5)    VALUE
               '96154'.
       01  W-MH-HCPCS-TABLE13 REDEFINES W-MH-HCPCS-FILL13.
           03  MH-ENTRY13 OCCURS 29 TIMES
                   ASCENDING KEY IS MH-HCPCS13
                   INDEXED BY MH-INDX13.
               05  MH-HCPCS13          PIC X(5).
       01  MH-MAX13                    PIC S9(7)   COMP-3
                                       VALUE +29.
