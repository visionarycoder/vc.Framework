using System.Diagnostics;
using Spectre.Console;

if (args is not ["framework", ..])
{
    AnsiConsole.MarkupLine("Usage: [bold]vc framework[/] --help");
    return args.Length == 0 ? 0 : 2;
}
var start = new ProcessStartInfo(OperatingSystem.IsWindows() ? "python" : "python3")
{
    UseShellExecute = false
};
start.ArgumentList.Add("-I");
start.ArgumentList.Add(Path.Combine(AppContext.BaseDirectory, "tools", "framework.py"));
foreach (var argument in args.Skip(1))
    start.ArgumentList.Add(argument);
try
{
    using var process = Process.Start(start);
    process.WaitForExit();
    return process.ExitCode;
}
catch (System.ComponentModel.Win32Exception error)
{
    Console.Error.WriteLine($"Cannot start Python 3.10 or later. {error.Message}");
    return 1;
}
