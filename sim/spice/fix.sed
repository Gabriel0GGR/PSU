# Correções hipotéticas do esquemático (só para simulação)
s/^RR60 \(\S*\) ctrl_p /RR60 \1 ctrl_m /
s/^CC10 ctrl_p /CC10 ctrl_m /
s/^XU6 n00127 /XU6 ctrl_p /
s/^XU2D ctrl_mt \(n00029\)/XU2D 0 \1/
$a Rref_m ctrl_m n00029 4.7k
