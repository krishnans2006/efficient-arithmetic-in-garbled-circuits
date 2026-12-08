#import "template.typ": bigeq, template
#import "@preview/simple-plot:0.3.0": plot, scatter

#show: template.with(
  title: [Efficient Arithmetic in Garbled Circuits: \ An Implementation],
  author: "Krishnan Shankar, Joseph Jiang",
  date: datetime(month: 12, day: 9, year: 2026),
  abstract: [
    #lorem(100)
  ],
)

= Introduction

The cost of multiplying two private integers depends on how the
multiplication is represented.
In a Boolean circuit, schoolbook multiplication forms partial products
with AND gates and sums them. Free-XOR allows the evaluator to compute
XOR gates locally @ICALP:KolSch08, and half-gates reduce the communication
for each AND gate to two ciphertexts @EC:ZahRosEva15. Even with these improvements,
a schoolbook multiplier for two $k$-bit integers requires a quadratic
number of bitwise partial products. Karatsuba's algorithm improves this to roughly
$O(k^1.585)$ gates.

Heath represents integers using arithmetic labels and constructs
multiplication as a system of constraints on those labels @EC:Heath24.
We implement his construction for short integers
in Python, including a constraint solver, garbler, and evaluator.
We also benchmark our implementation to check the paper's predicted join width
and compare the time spent in each stage.

== Motivation

Suppose a bank wishes to compute a risk factor $s$ for every customer. The
bank holds model weights $w_i$ and an offset $b$, and the customer holds financial metrics
$m_i$.

$ s = sum_(i=1)^n w_i m_i + b $

The bank wishes to learn the score while keeping its weights private, and
the customer wishes to disclose only what the score itself reveals about
their financial metrics. Secure two-party computation is therefore an
effective solution.

Each term $w_i m_i$ multiplies a private bank weight by a private
customer metric. Computing one score requires $n$ such multiplications,
so reducing the garbled material needed for each multiplication saves bits
across all $n$ terms.

In this report, we measure *efficiency* by the amount
of garbled material necessary to represent an arithmetic operation. For a conventional
Boolean multiplier, AND gates can contribute significantly to the cost, as
shown earlier.

In this paper, Heath proposes a much more efficient construction to represent
arithmetic operations. Given a fixed security parameter $lambda$, he shows that the
garbled material for multiplying two $k$-bit short integers grows linearly with $k$ @EC:Heath24.

== History

This field includes a foundational set of papers, such as Yao's original proposal of garbled circuits @FOCS:Yao86. In it, Yao created a structure for two parties to evaluate a function with private inputs.

Then, Kolesnikov and Schneider showed that choosing related wire labels lets the evaluator compute a bitwise XOR gate locally @ICALP:KolSch08. Zahur, Rosulek, and Evans later showed how to garble an AND gate with two ciphertexts while retaining Free-XOR  @EC:ZahRosEva15.

Building upon Free-XOR, Ball, Malkin, and Rosulek showed that choosing labels with a specific arithmetic structure can make integer addition free as well as certain arithmetic operations, like multiplication by a public constant, without  @CCS:BalMalRos16.

In 2021, Heath and Kolesnikov demonstrated that changing the representation of a value can reduce the communication cost when garbling @CCS:HeaKol21. Their construction used a one-hot garbling, where a value $v$ can be converted into a one-hot vector. Their paper showed that using this technique, an evaluator could learn a value masked by the garbler and use the masked intermediate value to build a garbled one-hot outer product.

In 2024, Heath used switch systems to connect this technique with arithmetic wire labels, allowing the circuit to convert between an integer and its one-hot representation @EC:Heath24.

== Applications

#lorem(50)

= Preliminaries

== Boolean Circuits

=== Arithmetic Operations in Boolean Circuits

=== Karatsuba's Algorithm

== Garbled Circuits

@FOCS:Yao86.

== Free XOR

@ICALP:KolSch08.

== "Two Halves Make a Whole"

@EC:ZahRosEva15.

= Theoretical Background

== Switch Systems

Subsections on various gates

== Arithmetic Operations in Switch Systems

== Short Integers

== Switch System Complexity

= Implementation

== Hash Function

== Garbling

== Evaluation

== Representing Arithmetic

= Benchmarks

== #lorem(5)

#lorem(50)

= Conclusion

#lorem(50)
