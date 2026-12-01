**Where to put an error correcting code on a quantum chip**

Qiskit Fall Fest 2026 - Project Submission

Project Title: Finding the best qubits on IBM Brisbane for a 3-qubit repetition code

Name: NIRMAL ARYA

Participation Mode: Online

Note: everything in this project is simulated on my computer with Qiskit Aer. I used the noise numbers (calibration data) of IBM's 127-qubit Brisbane chip that come with Qiskit. Nothing here was run on a real quantum computer yet.


1. Project Description

The 3-qubit repetition code is the first error correcting code most people learn. But tutorials don't tell you which qubits on the chip you should run it on.

This matters because qubits on the same chip are not equal. Some have more readout error, some lose their state faster, and some links between qubits are almost broken.

On IBM Brisbane there are 342 different ways to pick 5 connected qubits in a line. Each one can hold the code (3 data qubits and 2 check qubits). I ran the code on all 342 in simulation, ranked them, and looked at why some are good and some are bad.

![circuit](results/circuit.png)


2. Objectives

1. Find every chain of 5 connected qubits on the chip.
2. Run the repetition code on each chain using the chip noise numbers.
3. Rank the chains and find the best one.
4. Check if the code is better than using one qubit with no protection.
5. Check if you can pick a good chain just by looking at the calibration numbers, without simulating.


3. Methodology

Quantum algorithm used: 3-qubit bit-flip repetition code. Two extra qubits check the parity of the data qubits (syndrome measurement).

Qiskit tools used: qiskit, qiskit-aer, qiskit-ibm-runtime (only for the Brisbane noise data).

Simulation or hardware: simulation only, with AerSimulator and the Brisbane noise model.

Steps:

1. Turn the chip layout into a graph and list every path of 5 connected qubits. A path and the same path backwards count once. This gives 342 chains.
2. On each chain the qubits are used as d0 - a0 - d1 - a1 - d2. Store 000 or 111 in d0, d1, d2.
3. Let the qubits wait for 5 microseconds. This is where they lose their state, based on each qubit's own T1 and T2.
4. Measure the two parity checks with 4 CNOT gates, then read all qubits.
5. Decide the stored bit by majority vote of d0, d1, d2. If it is wrong, that is a logical error.
6. Run all 342 chains with 4,000 shots each. Then run the top 20 again with 40,000 shots, because with fewer shots the top of the list is partly luck.
7. Also test each of the 127 qubits alone with no protection, with the same wait time.
8. Make a quick guess for each chain from the calibration numbers only (readout error + decay + gate errors), and compare it with the simulation.


4. Results and Discussion

All numbers come from running python find_best_chains.py (about 30 seconds).

1. Best chain: 84-83-92-102-103, logical error 0.17%
2. Middle (median) chain: 0.66%
3. Worst chain: 25-24-34-43-42, logical error 12.24%
4. The worst chain is about 72 times worse than the best one, with the same code.
5. Qubits 0-1-2-3-4 (the first ones you would pick) are only number 140 out of 342.
6. Best single qubit with no protection: 1.40%. Middle single qubit: 3.11%.

![spread](results/error_spread.png)

Why the worst chain is bad: the link between qubits 24 and 25 is basically broken (gate error 100% in the data). Qubits 24, 42 and 43 also have high readout error (13.5%, 11.7%, 8.9%). Every chain that uses the 24-25 link is near the bottom.

Why the best chain is good: its three data qubits (84, 92, 103) have about 1% readout error or less and long T1. It also has a weak qubit, 102, but 102 is only used as a check qubit, not to store data.

![chip map](results/chip_map.png)

This "where the weak qubit sits" thing turned out to matter a lot:

- chains where 102 is a check qubit: best rank 1, median rank 42
- chains where 102 stores data: best rank 187, median rank 238

So a weak qubit is much less harmful as a check qubit than as a data qubit.

Is the code worth it? On most of the chip, yes. 325 of 342 chains beat a normal single qubit, and 287 of 342 beat even the best single qubit. The rest are worse than no code at all.

![best vs worst](results/best_vs_worst.png)

Can you just read the calibration table? Mostly yes. The quick guess ranks the chains almost the same way as the simulation (Spearman correlation 0.96) and picks the same best chain.

![estimate vs simulation](results/estimate_vs_simulation.png)

About luck: with 4,000 shots the top chains looked better than they are. 19 of the top 20 got worse when run again with 40,000 shots, and some moved more than 10 places. That is why the final pick uses the second run.


5. Conclusion

What I did:

1. Built a tool that tests the repetition code on every chain of a chip and ranks them.
2. Found that on Brisbane the best chain is about 72 times better than the worst and 8 times better than the best single qubit.
3. Found two simple rules: don't use chains with a broken link, and put weak qubits in check positions, not data positions.
4. Showed that a quick guess from calibration numbers picks almost the same chains as the full simulation.

Limitations:

1. All results are from simulation, not a real quantum computer.
2. It uses one saved set of Brisbane calibration numbers. Real chips change every day, so the tool should be run again with fresh numbers.
3. The noise model treats errors as independent. Crosstalk between qubits is not included.
4. The bit-flip code only fixes bit-flip errors, not phase errors.
5. Only one round of parity checks is used.

Future work:

1. Run the best and worst few chains on a real IBM quantum computer and compare with the simulation.
2. Try the phase-flip code and longer codes (5 data qubits).
3. Make it pick the best chain automatically inside the Qiskit transpiler.


6. Project Repository

https://github.com/November-Alpha007/qubit-chain-finder

How to run:

```
pip install -r requirements.txt
python find_best_chains.py
```

Use python find_best_chains.py --quick for a fast test.

Files:

- find_best_chains.py - main script, makes everything in results/
- chain_finder/chip.py - reads the chip layout and finds the chains
- chain_finder/circuits.py - the code circuit and the single qubit test
- chain_finder/simulate.py - noise model and counting errors
- chain_finder/estimate.py - quick guess from calibration numbers
- results/ - ranking tables, summary and figures


7. References

1. Qiskit documentation: https://docs.quantum.ibm.com/
2. Qiskit Aer: https://qiskit.github.io/qiskit-aer/
3. Nielsen and Chuang, Quantum Computation and Quantum Information, Chapter 10 (error correction)
4. P. Murali, J. M. Baker, A. Javadi-Abhari, F. T. Chong and M. Martonosi, Noise-Adaptive Compiler Mappings for Noisy Intermediate-Scale Quantum Computers, ASPLOS 2019. https://arxiv.org/abs/1901.11054
