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