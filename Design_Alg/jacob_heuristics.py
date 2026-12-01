#Conflict based heuristic
#Uses MRV first and checks neighboring cells for a tie
#Built neighbors at start to cut back runtime

import random
import time

def build_peers():
    peers={}

    for row in range(9):
        for col in range(9):
            neighbors=[]

            for r in range(9):
                for c in range(9):

                    if row==r and col==c:
                        continue

                    same_row=r==row
                    same_col=c==col
                    same_box=(row//3==r//3 and col//3==c//3)

                    if same_row or same_col or same_box:
                        neighbors.append((r,c))

            peers[(row,col)]=tuple(neighbors)
    return peers
PEERS = build_peers()

def conflict_heuristic(self):
    fewest=10
    most_conflicts=-1
    chosen=(None,None)

    for row in range(9):
        for col in range(9):
            if self.grid[row][col]!= self.empty_cell:
                continue

            possible = self.domains[row][col]
            size=len(possible)
            if size==0 or size>fewest:
                continue

            conflicts=0

            #check how many numbers neighbors share
            for r, c in PEERS[(row,col)]:
                if self.grid[r][c]== self.empty_cell:
                    conflicts += len(possible & self.domains[r][c])

            #choose fewest options first then highest conflicts
            if size<fewest or conflicts>most_conflicts:
                fewest=size
                most_conflicts=conflicts
                chosen=(row,col)
    return chosen

#Min-conflicts iterated local search, based on Musli and Winter

def line_cost(values):
    #how many digits 1-9 are missing from a row or column
    return 9 - len(set(values))


def ils_cost(grid):
    #paper's cost: missing digits over every row and column, 0 means solved
    cost=0
    for i in range(9):
        cost += line_cost(grid[i])
        cost += line_cost([grid[r][i] for r in range(9)])
    return cost


def conflicting_cells(grid, fixed):
    row_count=[[0]*10 for _ in range(9)]
    col_count=[[0]*10 for _ in range(9)]
    for r in range(9):
        for c in range(9):
            row_count[r][grid[r][c]] += 1
            col_count[c][grid[r][c]] += 1

    cells=[]
    for r in range(9):
        for c in range(9):
            value=grid[r][c]
            if not fixed[r][c] and (row_count[r][value]>1 or col_count[c][value]>1):
                cells.append((r,c))
    return cells


def fill_boxes(grid, rng):
    #fill each empty cell so every 3x3 box holds 1-9 exactly once
    for box_row in range(0,9,3):
        for box_col in range(0,9,3):
            cells=[(r,c) for r in range(box_row,box_row+3) for c in range(box_col,box_col+3)]
            missing=list(set(range(1,10)) - {grid[r][c] for r,c in cells})
            rng.shuffle(missing)
            for r,c in cells:
                if grid[r][c]==0:
                    grid[r][c]=missing.pop()


def swap_change(grid, a, b):
    #cost change if cells a and b (same box) swap
    #only their 2 rows and 2 columns can change, so only those are recounted
    (r1,c1),(r2,c2)=a,b
    rows={r1,r2}
    cols={c1,c2}

    def part_cost():
        total=sum(line_cost(grid[r]) for r in rows)
        total += sum(line_cost([grid[r][c] for r in range(9)]) for c in cols)
        return total

    before=part_cost()
    grid[r1][c1],grid[r2][c2]=grid[r2][c2],grid[r1][c1]
    after=part_cost()
    grid[r1][c1],grid[r2][c2]=grid[r2][c2],grid[r1][c1]
    return after-before


def swap_key(a, b):
    return (a,b) if a<b else (b,a)

def min_conflicts_search(self, grid, fixed, rng, deadline, iteration_limit, accept_prob, tabu_tenure):
    #paper Algorithm 1: min-conflicts with a tabu list
    current=ils_cost(grid)
    best=current
    best_grid=[row[:] for row in grid]
    tabu={}          #swap -> step when it is allowed again
    step=0
    no_improve=0

    while best>0 and no_improve<iteration_limit and time.perf_counter()<deadline:
        step += 1
        self.ils_steps += 1

        #1. pick a random cell that is in conflict
        in_conflict=conflicting_cells(grid, fixed)
        if not in_conflict:
            break
        cell=rng.choice(in_conflict)

        #2. try a swap with every other unfixed cell in its box
        box_row,box_col=cell[0]//3*3, cell[1]//3*3
        best_any=None
        best_free=None
        for r in range(box_row,box_row+3):
            for c in range(box_col,box_col+3):
                if fixed[r][c] or (r,c)==cell:
                    continue
                change=swap_change(grid, cell, (r,c))
                if best_any is None or change<best_any[0]:
                    best_any=(change,(r,c))
                if tabu.get(swap_key(cell,(r,c)),0)<=step:
                    if best_free is None or change<best_free[0]:
                        best_free=(change,(r,c))

        if best_any is None:
            no_improve += 1
            continue

        move=None
        #aspiration: a tabu swap is allowed if it beats the best cost so far
        if best_free is None or best_any[0]<best_free[0]:
            if current+best_any[0]<best:
                move=best_any
        #otherwise take the best non-tabu swap if it lowers the cost,
        #or sometimes even if it doesn't, to get out of a local optimum
        if move is None and best_free is not None:
            if best_free[0]<0 or rng.random()<=accept_prob:
                move=best_free

        if move is not None:
            change,partner=move
            (r1,c1),(r2,c2)=cell,partner
            grid[r1][c1],grid[r2][c2]=grid[r2][c2],grid[r1][c1]
            current += change
            tabu[swap_key(cell,partner)]=step+tabu_tenure

        #3. keep the best grid, count steps with no improvement
        if current<best:
            best=current
            best_grid=[row[:] for row in grid]
            no_improve=0
        else:
            no_improve += 1

    return best_grid, best

class OutOfCalls(Exception):
    pass


def forward_checking_fill(self, grid, call_limit, heuristic):
    #perturbation step: fill the empty cells with backtracking + forward checking
    #heuristic "conflict" = my interim heuristic, "mrv" = fewest options first (paper)
    #returns "solved", "no solution" or "limit"; cells filled so far stay filled
    helper=type(self)(grid, variable_heuristic=heuristic, use_arc_consistency=False)
    helper.preprocess_domains()
    calls=0

    def search():
        nonlocal calls
        calls += 1
        if calls>call_limit:
            raise OutOfCalls

        if any(not helper.domains[r][c] for r in range(9) for c in range(9)):
            return False

        row,col=helper.select_variable()
        if row is None:
            return True

        #smallest value first, like the paper
        for value in sorted(helper.domains[row][col]):
            saved=[[d.copy() for d in line] for line in helper.domains]
            helper.grid[row][col]=value
            helper.domains[row][col]={value}

            if helper.update_domains(row, col, value) and search():
                return True

            helper.grid[row][col]=0
            helper.domains=saved
            self.backtrack_steps += 1
        return False

    try:
        result="solved" if search() else "no solution"
    except OutOfCalls:
        result="limit"

    self.recursive_calls += calls
    for r in range(9):
        grid[r]=helper.grid[r][:]
    return result

def solve_ils(self, time_limit=5.0, iteration_limit=1620, accept_prob=0.15, tabu_tenure=4,
              reset_factor=1.0, alpha=0.8, fc_call_limit=2000, use_cp=True,
              fc_heuristic="conflict", seed=None):
    #paper Algorithm 2. Settings from [3]: 5 s limit for 9x9, iteration limit 20 x 81 cells,
    #accept 15%, tabu 0.05 x 81 cells (about 4), reset factor 1.0 shrinking by 0.8
    #fc_call_limit replaces the paper's 5 s forward checking limit so runs repeat exactly
    rng=random.Random(seed)
    deadline=time.perf_counter()+time_limit
    self.ils_steps=0
    self.perturbations=0
    self.solved_by=None
    self.solved=False

    #1. arc consistency then any cell with one value left counts as fixed
    self.preprocess_domains()
    if not self.maintain_arc_consistency():
        return False
    grid=[row[:] for row in self.grid]
    fixed=[[len(self.domains[r][c])==1 for c in range(9)] for r in range(9)]
    for r in range(9):
        for c in range(9):
            if fixed[r][c]:
                grid[r][c]=next(iter(self.domains[r][c]))
    if all(all(row) for row in fixed):
        self.solved_by="arc consistency"

    #2. random start where every box is already correct
    fill_boxes(grid, rng)

    while self.solved_by is None and time.perf_counter()<deadline:
        #3. local search
        grid,cost=min_conflicts_search(self, grid, fixed, rng, deadline,
                                       iteration_limit, accept_prob, tabu_tenure)
        if cost==0:
            self.solved_by="local search"
            break

        #4. perturbation: empty the conflicting cells plus a share of the other unfixed cells
        self.perturbations += 1
        to_empty=set(conflicting_cells(grid, fixed))
        others=[(r,c) for r in range(9) for c in range(9)
                if not fixed[r][c] and (r,c) not in to_empty]
        rng.shuffle(others)
        to_empty.update(others[:int(len(others)*reset_factor)])
        for r,c in to_empty:
            grid[r][c]=0

        #refill with forward checking (use_cp=False refills randomly, for comparison)
        if use_cp and forward_checking_fill(self, grid, fc_call_limit, fc_heuristic)=="solved":
            self.solved_by="forward checking"
            break

        fill_boxes(grid, rng)
        reset_factor *= alpha

    if self.solved_by is not None:
        self.grid=grid
        self.solved=True
    return self.solved