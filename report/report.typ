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


=== Private Inner Products

The bank’s risk score is the inner product of its private weights and the customer’s private metrics, plus an offset. Heath shows that the circuit can sum the products before converting the result back to the representation used for multiplication. This requires only one conversion for the entire sum, saving the cost of converting each intermediate product @EC:Heath24.

=== Private Neural Network Inference

Other practical usages include private neural network inference, such as when sensitive data is used to make a prediction on a cloud service provider. Sander et. al implements distributed private convolutional neural network inference utilizing arithmetic garbled circuits, as much of the necessary compute lives within arithmetic @TCHES:SBBE25. A convolution in a CNN computes a lot of weighted sums, and as a result efficient arithmetic garbling is of particular interest.

=== Private Biometric Matching

ABY2.0 is a proposed solution for biometric matching that leverages 2PC that computes squared Euclidean distance between feature vectors in order to find the closest match. The distance calculation is just a sum of squared differences between each member of the feature vector, which lends itself handily to efficient arithmetic garbling.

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

== Circular Correlation Robust Hashing

= Theoretical Background

== Switch Systems

Heath represents arithmetic computations not with Boolean circuits, but rather with the novel switch system design. In a switch system, each wire holds a value modulo $2^k$, and each gate represents a relationship among its wires, distinguished by a nonce or gate ID $nu$. Notably, certain gates in a switch system allow for backwards computation. If a gate contains $3$ wires $x,y,z$ such that $[x + y = z]_(2^k)$, knowing the values of any $2$ wires allows the evaluator to deduce the final wire's value @EC:Heath24.

=== Switch Gates

The switch gate is a type of gate in a switch system that connects two wires $x$ and $y$ with a single control bit $"ctrl"$. If the control bit is $0$, the switch enforces that $x = y$, so knowing the value on either wire forces the other to be equal. If $"ctrl" = 1$, the switch places no such constraint on the two wires @EC:Heath24.

=== Join Gates

Similar to a switch gate, a join gate ingests two wires $x$ and $y$ and enforces $x = y$ @EC:Heath24.

=== Affine Gates

An affine gate takes any number of input wires $x_0, x_1, x_2, dots, x_n$ and an output gate $y$. The gate also encodes an equation with the format of a weighted sum with an offset. For example, an affine gate may take in $x_0, x_1, x_2$ and $y$ such that $y = 3x_0 + x_1 - x_2 + 6$. Similarly to switch and join gates, knowing the output and $n-1$ of the input wires can deduce the missing input, and knowing all the inputs determines the output.

=== Modulo Gates

A modulo gate takes in an input and output gate and computes the modulo based upon the output gate's $k$.

=== Division Gates

A division gate takes in an input and output gate and keeps the top $k$ bits of the input, where $k$ matches the output wire's width. The construction guarantees the division will not contain a remainder.

== Evaluating a Switch Gate

Each wire $w$ has a _zero label_ $K_w^0$, the label encoding value of $0$. The label encoding $x$ is then $K_w^0 + x dot Delta$, where $Delta$ is a global offset chosen by the garbler and not revealed to the evaluator. The evaluator only holds a single label per wire as conventional with GC, which looks uniformly random. As with Free-XOR, $Delta$ is chosen such that the lsb is $1$.

To reveal the control bit, a switch $y <- x tack.r "ctrl"$ has a single-bit control wire. The evaluator must learn $"ctrl"$ in the clear. Let $K_"ctrl"$ be the label the evaluator holds, and let $b = "lsb"(K_"ctrl"^0)$ be the single bit the garbler sends for this switch. The evaluator can compute $"ctrl"$ as follows.

The label the evaluator holds is $K_"ctrl" = K_"ctrl"^0 xor "ctrl" dot Delta$.
Taking the lsb of both sides yields the following:
$ "lsb"(K_"ctrl") = "lsb"(K_"ctrl"^0) xor "ctrl" dot "lsb"(Delta). $
Since $Delta$ is sampled with $"lsb"(Delta) = 1$, this simplifies to
$ "lsb"(K_"ctrl") = b xor "ctrl". $
The evaluator can read $"lsb"(K_"ctrl")$ directly off its label, and it knows $b$
because the garbler sent it. XORing the two cancels $b$:
$ "lsb"(K_"ctrl") xor b = "ctrl". $

The garbler defines
$K_y^0 = K_x^0 + H(K_"ctrl"^0, nu)$, so the zero labels of $x$ and $y$ differ by
$H(K_"ctrl"^0, nu)$.
- If $"ctrl" = 0$, the evaluator's control label is exactly $K_"ctrl"^0$, so it
  can compute $H(K_"ctrl", nu)$ itself. This equals the difference between the
  $x$ and $y$ labels, and since $x = y$ in this case, the evaluator adds it to
  obtain $K_y$ from $K_x$, or subtracts it to go from $K_y$ to $K_x$.
- If $"ctrl" = 1$, the evaluator holds $K_"ctrl"^0 xor Delta$. Unless the evaluator knows $Delta$, they cannot recover the zero label $K_"ctrl"^0$ to leak the label of $y$.

The evaluator therefore learns every control in the clear. @obliv addresses this.

== Oblivious Switch Systems <obliv>

Evaluating a switch reveals its control bit to the evaluator in the clear. If a control bit is tied to a private input, the evaluator may extract information about them. For example, consider an AND gate: $z <- x tack.r not y; space z bowtie (0 tack.r y)$. Its
controls are $y$ and $not y$, so the evaluator sees which switch closes and learns $y$. Heath calls this a _half gate_ @EC:Heath24[Thm. 2].

To prevent leakage, the garbler samples random masks from a distribution $D$ and supplies them to the system as extra inputs. The evaluator never sees them. A switch system is _oblivious_ if the distribution of its controls is the same for
every input, so that a simulator can reproduce them without knowing the input @EC:Heath24[Def. 9]. For AND, the garbler includes a Beaver triple $(alpha, beta, alpha beta)$ with $alpha, beta$ uniform bits, and computes $ x dot (y xor beta) xor beta dot (x xor alpha) xor alpha beta = x y $ using two half gates. The revealed controls are $y xor beta$ and $x xor alpha$, which are uniform, so the evaluator doesn't learn anything. This does add $2lambda$ bits of garbled material, where lambda is the security parameter.

== Arithmetic Operations in Switch Systems

For $k$-bit words, addition, subtraction, and multiplication by some public constant can all be represented in a single affine gate. However, multiplication between two *private* inputs cannot be supported with a single affine gate.

Without a multiplication gate, a switch system needs to utilize some of the previous constructions to build a half-multiplier. The half-multiplier takes in a one-hot encoded $x$ and word-encoded $y in bb(Z)_(2^k)$, scales $x$ by some scalar $s$ and then joins $s$ with $y$. Since $x$ is one-hot, the join enforces that index $x$ will contain $y$. Then, the construction creates an affine gate that multiplies each element of scaled $x$ by its index and sums that to produce $x y$ on the output wire.

== Short Integers

The nature of the construction lends itself to integers modulo $2^k$ where $k$ is relatively small, $k = O(log n)$ to be precise. This allows for the one-hot encodings, which have length $2^k$, to be created in polynomial time.

It should be noted that a half multiplier alone does not immediately allow for oblivious multiplication between two shorts. Its input is a one-hot vector $bold(h) = cal(H)(x)$, whose entries serve as switch controls, and the evaluator learns every control in the clear. The evaluator would therefore see which position holds the $1$, which is exactly the value $x$. To avoid this, Heath masks each value $x$ and stores it.

A *short* encoding $"short"(x) = (bold(h_x), alpha)$ consists of a uniform mask $alpha$ known only to the garbler along with a one-hot encoding of $h_x = x + alpha$. The evaluator then sees the one-hot vector with a $1$ at position $x + alpha$, which appears uniformly random @EC:Heath24[§5.1].

For multiplication, the paper uses two half multipliers in conjunction.

#figure(
  block[
    + $( (bold(h)_x, alpha) = "short"(x) ) dot
      ( (bold(h)_y, beta) = "short"(y) ) ≜$
    + $y arrow.l "short-to-word"("short"(y))$
    + $(x + alpha) dot y arrow.l "half-mul"(bold(h)_x, y)$
    + $(y + beta) dot alpha arrow.l "half-mul"(bold(h)_y, alpha)$
    + $x y arrow.l (x + alpha)y - (y + beta)alpha + alpha beta$
    + *return* $"word-to-short"(x y)$
  ],
  kind: "algorithm",
  supplement: [Algorithm],
  caption: [Multiplication of two shorts, adapted from Heath
    @EC:Heath24[§5.1, “Operations on shorts”].],
) <alg-short-mul>

Note that the conversions between shorts and words are necessary to align the outputs. As we will explore in the next section, these operations are expensive and will contribute to the complexity.


== Switch System Complexity

Switch system complexity is primarily measured via communication cost. A wire over
$bb(Z)_(2^k)$ has _width_ $k$, and its label is a vector of $lambda$ elements of $bb(Z)_(2^k)$, so each label is $k lambda$ bits long, where $lambda$ is the security parameter. With a join gate with width $k$, if the evaluator holds one of the ends, they still need the corresponding label on the other end. To solve this, the garbler sends over the difference between the labels on each side, which results in $k lambda$ communication per join gate.

Summing the widths of all joins gives the system's _join width_, and total material is approximately $"join-width"(S) dot lambda$ bits @EC:Heath24. We therefore compare constructions by join width.

Certain gates, however, are free.

- Affine, modulus, and division gates define their output labels as a fixed function of their input labels, which can be computed locally by the evaluator and requires no communication between the garbler and evaluator.
- Switches only require $1$ bit revealing $"ctrl"$, which is negligible compared to the cost of joins.

Because join width is significantly more expensive than control bits, it is sufficient to benchmark the garbled material sent from switch systems solely by joins.

All costs below are for the oblivious
versions of the constructions (see @obliv).

#figure(
  table(
    columns: (auto, auto),
    align: (left, center),
    stroke: 0.5pt,
    [*Operation*], [*Bits joined*],
    [Oblivious AND], [$2$],
    [Half multiplier], [$k$],
    [`word-to-short`], [$2k - 1$],
    [Short add, subtract, scale by constant], [$2k - 1$],
    [Short multiplication], [$4k - 1$],
  ),
  caption: [Join width of operations on shorts],
) <tab-costs>

Addition, subtraction, and scaling by a constant are free on words, so on shorts the only expense is calling $"word-to-short"$. A short multiplication uses two half multipliers and one conversion, joining $k + k + (2k - 1) = 4k - 1$ bits, or $(4k - 1) lambda$ bits of material, compared with about $1.5 k^2 lambda$ for schoolbook Boolean multiplication @EC:Heath24.

We note that $"word-to-short"$ accounts for about $2k-1$ of $4k-1$ bits, which is why long computations with many operations can delay them until necessary.

= Implementation

== Hash Function

== Garbling

== Evaluation

== Representing Arithmetic

= Benchmarks

== Garbled Multiplication Bit Allocation



= Conclusion

#lorem(50)
