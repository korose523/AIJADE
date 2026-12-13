using Aijade.Research.SkillBench;

namespace Aijade.Tests;

[Collection(TimeBudgetGroup.Name)]
public sealed class DifferentialLiteralTests
{
    private static BenchTask Fixture(string expected) =>
        new("synthetic-bigint", "Return the declared constant.", BenchCategory.Logic, BenchTier.Easy,
            [new BenchCase("[\"seed\"]", expected)]) { PublicContract = "Integer leaves are BigInt." };

    [Theory]
    [InlineData("[7n,-8n,0n]", "[7n,-8n,0n]")]
    [InlineData("[9007199254740993n,-9007199254740993n]", "[9007199254740993n,-9007199254740993n]")]
    [InlineData("{x:[1n,{y:-5n}],z:null}", "{\"x\":[1n,{\"y\":-5n}],\"z\":null}")]
    [InlineData("[1,1n,'1',true,null]", "[1,1n,\"1\",true,null]")]
    [InlineData("-9007199254740993n", "-9007199254740993n")]
    public void Public_failure_captures_an_exact_reusable_literal(string expression, string expected)
    {
        var sandbox = new Sandbox { IsolateArguments = true };
        var program = $"const solve = () => ({expression});";
        var failure = Assert.Single(sandbox.RunTask(program, Fixture("false")).Failures);
        Assert.Null(failure.Error);
        Assert.Equal(expected, failure.Actual);
        Assert.True(sandbox.RunTask(program, Fixture(failure.Actual!)).Ok);
    }

    [Fact]
    public void Perturbed_reference_accepts_itself_and_rejects_null_or_an_adjacent_integer()
    {
        const string reference = "function solve() { return [9007199254740993n, -9n]; }";
        const string wrong = "function solve() { return [9007199254740992n, -9n]; }";
        const string lost = "function solve() { return [null, null]; }";
        var sandbox = new Sandbox { IsolateArguments = true };
        var source = Fixture("[9007199254740993n,-9n]");
        Assert.True(sandbox.RunTask(reference, source).Ok);
        var hidden = DifferentialTesting.HiddenSuite(source, reference, sandbox);
        Assert.NotEmpty(hidden.Tests);
        var acceptsReference = sandbox.RunTask(reference, hidden).Ok;
        var acceptsNulls = sandbox.RunTask(lost, hidden).Ok;
        var acceptsNeighbor = sandbox.RunTask(wrong, hidden).Ok;
        Assert.Equal((true, false, false), (acceptsReference, acceptsNulls, acceptsNeighbor));
        Assert.All(hidden.Tests, item => Assert.Equal("[9007199254740993n,-9n]", item.Expected));
    }

    [Fact]
    public void Run_preserves_an_example_with_two_different_integer_values()
    {
        const string reference = "function solve(text) { return [text === 'seed' ? 0n : 23n]; }";
        const string changed = "function solve(text) { return [text === 'seed' ? 0n : 22n]; }";
        var task = Fixture("[0n]");
        var sandbox = new Sandbox { IsolateArguments = true };
        Assert.True(sandbox.RunTask(reference, task).Ok);
        Assert.True(sandbox.RunTask(changed, task).Ok);
        var result = Assert.Single(DifferentialTesting.Run(
            [task], new Dictionary<string, string> { [task.Id] = reference },
            new Dictionary<string, IReadOnlyCollection<string>> { [task.Id] = new[] { reference, changed } }));
        Assert.True(result.HiddenCases > 0);
        Assert.Equal(2, result.Candidates);
        Assert.Equal(1, result.Disagreeing);
        Assert.Contains("reference [23n], candidate [22n]", Assert.Single(result.Examples), StringComparison.Ordinal);
    }
}
