import math


def data_qubit_failure(q, chain, qubits, links, idle_time):
    c = qubits[q]
    decay = 0.5 * (1 - math.exp(-idle_time / c["t1"]))
    gate = 0.0
    i = chain.index(q)
    for j in (i - 1, i + 1):
        if 0 <= j < len(chain):
            gate += links[frozenset((q, chain[j]))]
    return c["readout"] + decay + 0.5 * gate


def chain_estimate(chain, qubits, links, idle_time):
    p = [data_qubit_failure(q, chain, qubits, links, idle_time) for q in (chain[0], chain[2], chain[4])]
    return p[0] * p[1] + p[0] * p[2] + p[1] * p[2]
