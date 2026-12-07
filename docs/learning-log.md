# Learning log

## 2026-11-30

- Set up the repository, the engine package, and the quality checks.
- Learned: Lock file confirms a clean and reproducible install because the pipeline will install everything from the lock file on a blank machine.
- Learned: Tests are written before the code because tests say what correct looks like and the code is written later to meet the tests.

## 2026-12-05: Phase 2 start, the pipeline in my own words

1. Why does the same salary start from a different figure in the two regimes?
   Answer: The same salary starts from a different figure because the standard deduction in the two regimes is different.
2. At which stage does the standard deduction apply, and why is it not a deduction "under 80"?
   Answer: Stage 2 (Note: Don't forget to answer the second half of this question!).
3. Why is the rebate applied before cess?
   Answer: Cess is 4% of tax which is actually payable. Rebate comes before cess because it reduces the amount of tax and then cess of 4% is applied to the overall tax after rebate.
4. Which numbers would a tax program store, and which would it recompute every time?
   Answer: Store: inputs (salary, other incomes, deductions claimed, regime choice, age, TDS paid) and rules (slab bands, rates, limits, rebate amounts, standard deduction, each tagged with its year and source). Recompute every time: everything derived (income per head, GTI, taxable income, slab tax, rebate, cess, tax payable).

## 2026-12-7: Phase 2 finish

1. Which figure took the longest to confirm, and why?
   Answer: Capital gains took the longest.
2. Did the calculator ever disagree with my hand calculation? What had I got wrong?
   Answer: No
3. Which rule am I still unsure about?
   Answer: None