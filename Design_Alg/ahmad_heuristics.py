# Simulated annealing solver (Lewis 2007, "Metaheuristics can solve sudoku puzzles")
import math
import random
import statistics

# To use:
#  solver = SudukoSolversWork(grid)
#  solver.solve_sa()
#   solver.print_sa_statistics()

#Changed by Trevor as my grid has 0's that mess up calculations

def sa_cost(self, grid):
    rows = sum(
        9 - len(set(row)) + (0 in row)
        for row in grid
    )

    cols = sum(
        9 - len({grid[r][c] for r in range(9)})
        + (0 in {grid[r][c] for r in range(9)})
        for c in range(9)
    )

    return rows + cols

def sa_partial_cost(grid, rows, cols):
    """sa_cost terms for only the given rows and columns (same formula as sa_cost)."""
    total = 0
    for r in rows:
        total += 9 - len(set(grid[r])) + (0 in grid[r])
    for c in cols:
        col = {grid[r][c] for r in range(9)}
        total += 9 - len(col) + (0 in col)
    return total

def sa_random_fill(self, fixed):
    #Fill each 3x3 block's nonfixed (meaning not clues) cells with that block's missing digits,
    # random order, basically just fill all randomly
    grid= [row[:] for row in self.grid]
    for br in range(0,9, 3):
        for bc in range(0, 9, 3):
            cells= [(r, c) for r in range(br,br + 3) for c in range(bc, bc + 3)] #per block
            missing= list(self.full_domain - {grid[r][c] for r, c in cells if fixed[r][c]}) #not fixed
            random.shuffle(missing)
            for r, c in cells:
                if not fixed[r][c]:
                    grid[r][c] = missing.pop()
    return grid

def ga_crossover(p1, p2):
    """Child takes each whole 3x3 box from p1 or p2 (50/50). Givens and 1-9 per box stay intact."""
    child = [row[:] for row in p1]
    for br in range(0, 9, 3):
        for bc in range(0, 9, 3):
            if random.random() < 0.5:
                for r in range(br, br + 3):
                    child[r][bc:bc + 3] = p2[r][bc:bc + 3]
    return child

def ga_pick(population, costs):
    """Tournament of 2: the lower-cost of two random population members."""
    i = random.randrange(len(population))
    j = random.randrange(len(population))
    return population[i] if costs[i] <= costs[j] else population[j]

# rows, columns and boxes of the 9x9 grid, as lists of (row, col)
SA_UNITS = (
    [[(r, c) for c in range(9)] for r in range(9)]
    + [[(r, c) for r in range(9)] for c in range(9)]
    + [[(br + i, bc + j) for i in range(3) for j in range(3)]
       for br in (0, 3, 6) for bc in (0, 3, 6)]
)

def fill_forced_cells(self):
    """Fill every forced cell before SA (Lewis 2007, CP + SA hybrid), repeating until nothing changes:
    - AC-3 (Sudoku.py) leaves some cells with one possible value: naked singles.
    - A digit with only one possible cell in a row, column or box goes there: hidden singles.
    Writes the values into self.grid. Returns False if the puzzle has a contradiction."""
    self.preprocess_domains()
    while True:
        if not self.maintain_arc_consistency() or any(not d for row in self.domains for d in row):
            return False
        for r in range(9):  # naked singles
            for c in range(9):
                if self.grid[r][c] == self.empty_cell and len(self.domains[r][c]) == 1:
                    self.grid[r][c] = next(iter(self.domains[r][c]))
        changed = False
        for unit in SA_UNITS:  # hidden singles
            for d in range(1, 10):
                spots = [(r, c) for r, c in unit if d in self.domains[r][c]]
                if not spots:
                    return False  # digit d fits nowhere in this unit
                r, c = spots[0]
                if len(spots) == 1 and self.grid[r][c] == self.empty_cell:
                    self.grid[r][c] = d
                    self.domains[r][c] = {d}
                    changed = True
        if not changed:
            return True


def solve_sa(self, alpha=0.99, stale_limit=20, max_reheats=20, ga_pop=10, ga_elite=5, ga_children=10):
    """Simulated annealing, swaps 2 non-fixed cells in the same block.
    Reheats w/ a GA child of the best grids after stale_limit chains with no improvement.
    """
    self.sa_iterations= 0
    self.reheats= 0
    # forced cells first (AC-3 + hidden singles): they become fixed like givens
    if not fill_forced_cells(self):
        self.solved = False
        return False  # contradiction: puzzle has no solution
    fixed= [[v != self.empty_cell for v in row] for row in self.grid]
    # non-fixed cells grouped by block, only blocks with 2+ of them can swap bc u swap both
    blocks= {}
    for r in range(9):
        for c in range(9):
            if not fixed[r][c]:
                blocks.setdefault((r // 3, c // 3), []).append((r, c))
    movable= [cell for cells in blocks.values() if len(cells) > 1 for cell in cells]
    chain_len= sum(len(cells) for cells in blocks.values()) ** 2  # (non-fixed)^2

    def swap(g, a, b):
        g[a[0]][a[1]],g[b[0]][b[1]]=g[b[0]][b[1]], g[a[0]][a[1]]
    def random_move():
        # pick random, then nbeighbor (in block)
        a= random.choice(movable)
        b= random.choice([x for x in blocks[(a[0] // 3, a[1] // 3)] if x != a])
        return a, b

    grid= self.sa_random_fill(fixed)
    cost= self.sa_cost(grid)
    run_best_cost, run_best_grid = cost, [row[:] for row in grid]  # best grid of this run
    elite = []  # (cost, grid): best grid of each finished run, lowest cost first

    if movable:
        #from article, starting temp is stddev of cost over a few random swaps
        probe= [row[:] for row in grid]
        sample= []
        for _ in range(100):
            swap(probe, *random_move())
            sample.append(self.sa_cost(probe))
        t0= statistics.pstdev(sample) or 1.0
        t, stale, prev_best= t0, 0, cost

        while cost > 0:
            best= cost  #lowest cost seen in this chain
            for _ in range(chain_len):
                a, b = random_move()
                rows, cols = {a[0], b[0]}, {a[1], b[1]}  # only the lines this swap touches
                before = sa_partial_cost(grid, rows, cols)
                swap(grid, a, b)
                delta = sa_partial_cost(grid, rows, cols) - before
                new_cost = cost + delta
                self.sa_iterations+= 1
                if delta <= 0 or random.random() < math.exp(-delta / t):
                    cost= new_cost
                    best = min(best, cost)
                    if cost < run_best_cost:
                        run_best_cost, run_best_grid = cost, [row[:] for row in grid]
                    if cost == 0:
                        break
                else:
                    swap(grid, a, b)  #rejected: undo the swap

            t *= alpha
            # no better than last chain = stale
            stale= 0 if best < prev_best else stale + 1
            prev_best= best

            if cost > 0 and stale >= stale_limit:  # stuck: reheat
                if self.reheats >= max_reheats:
                    break
                self.reheats += 1
                # GA step: breed the restart grid from the best grids so far
                elite.append((run_best_cost, run_best_grid))
                elite.sort(key=lambda e: e[0])
                del elite[ga_elite:]
                population = [g for _, g in elite]
                while len(population) < ga_pop:
                    population.append(self.sa_random_fill(fixed))
                costs = [self.sa_cost(g) for g in population]
                children = [
                    ga_crossover(ga_pick(population, costs), ga_pick(population, costs))
                    for _ in range(ga_children)
                ]
                grid = min(children, key=self.sa_cost)
                cost= prev_best= self.sa_cost(grid)
                run_best_cost, run_best_grid = cost, [row[:] for row in grid]
                t, stale = t0, 0

    self.solved= cost == 0
    if self.solved:
        self.grid= grid
        return True
    # SA/GA gave up: CSP backtracking on the puzzle (not on the SA grid)
    return self.solve()

def print_sa_statistics(self):
    print("\n--- Simulated Annealing Statistics ---")
    print(f"Solved: {self.solved}")
    print(f"Swaps tried: {self.sa_iterations}")
    print(f"Reheats: {self.reheats}")
